"""KrediLens — T5.2 ek değişken denemeleri (analiz aşaması; FEATURE_COLS değişmez).

Yöntem (CLAUDE.md T5.2 ve Bölüm 2):
  - Adaylar: src/data/leakage.py CANDIDATE_GROUPS (başvuru anındaki kredi raporu alanları), ham veriden
    src/data/candidates.py ile yalnızca eğitim ve doğrulama için çıkarılır.
  - Her aday için iki kontrol: (a) veri sözlüğüne göre başvuru anında biliniyor mu (gerekçesi leakage.py'de),
    (b) eğitim kümesinde tek başına ROC-AUC < 0,80 (single_feature_auc_check). Ayrıca yıllara göre eksik oranı.
  - Değişken kümeleri aynı LightGBM ayarıyla (T4.1 sabit parametreleri) eğitilir; ağaç sayısı A'da erken
    durdurmayla seçilir. Küme seçimi A ROC-AUC'sine göre; doğrulama B yalnızca teyit ve eşli fark içindir.
  - Aday ön işlemesi: sayısal adaylar eğitim medyanıyla doldurulur + eksiklik göstergesi; addr_state one-hot
    (seyrek seviyeler birleşir). Tüm parametreler yalnızca eğitimden.
  - Kontrol: büro alanları 2012 ortasından önce kayıtlı olmadığı için, aynı denemeler büro verisinin bulunduğu
    eğitim satırlarıyla da yapılır (dönem etkisini değişken etkisinden ayırmak için temel küme de bu satırlarda).
Test kümesi açılmaz.

Kullanım:
    python -m src.models.feature_selection [--n-boot 1000] [--n-jobs 4]
"""
from __future__ import annotations

import argparse
import json
import time
from pathlib import Path

import lightgbm as lgb
import matplotlib.pyplot as plt
import numpy as np
import pandas as pd
import sklearn
from sklearn.compose import ColumnTransformer
from sklearn.impute import SimpleImputer
from sklearn.preprocessing import OneHotEncoder

from src.data.leakage import (
    CANDIDATE_CATEGORICAL, CANDIDATE_GROUPS, FEATURE_COLS, ID_COL, assert_no_leakage, is_leaky,
    single_feature_auc_check,
)
from src.evaluation.metrics import evaluate, ks_statistic, paired_bootstrap_diff, roc_auc
from src.models.preprocessing import (
    DATE_COL, DEFAULT_MIN_FREQUENCY, PROJECT_ROOT, build_preprocessor, load_split, split_valid_ab,
)
from src.models.train_gbm import (   # ortak şekil stili de yüklenir
    FIG_DIR, INK2, LGBM_PARAMS, MUTED, RANDOM_STATE, REPORTS, SERIES, TR_AXIS, fit_lgbm, git_commit, tr_num,
)

INTERIM = PROJECT_ROOT / "data" / "interim"
OUT = REPORTS / "features"
AUC_LIMIT = 0.80
BUREAU_MARKER = "tot_cur_bal"     # büro grubunun kayıtlı olduğunu gösteren alan

# Denenecek kümeler: (ad, gruplar, eğitim satırları: "all" ya da "bureau")
FEATURE_SETS = [
    ("S0_base", [], "all"),
    ("S1_history", ["history"], "all"),
    ("S2_history_bureau", ["history", "bureau"], "all"),
    ("S3_all", ["history", "bureau", "state"], "all"),
    ("R0_base_bureau_rows", [], "bureau"),
    ("R2_history_bureau_bureau_rows", ["history", "bureau"], "bureau"),
    ("R3_all_bureau_rows", ["history", "bureau", "state"], "bureau"),
]
REFERENCE = "S0_base"
RANK_SOURCE = "S2_history_bureau"   # kompakt kümeler için aday sıralaması bu modelin kazancından
TOP_K = [5, 10, 15, 20]


def candidate_ranking(imp: pd.DataFrame) -> pd.DataFrame:
    """Aday sütunların kazanç paylarını ham sütun adında toplar (eksiklik göstergesi dahil)."""
    d = imp[imp["feature"].str.startswith("cand_")].copy()
    d["column"] = d["feature"].str.split("__", n=1).str[-1].str.replace("missingindicator_", "", regex=False)
    return d.groupby("column", as_index=False)["gain_share"].sum().sort_values("gain_share", ascending=False)


# ---------------------------------------------------------------------------
# Veri
# ---------------------------------------------------------------------------
def load_with_candidates(name: str) -> tuple[pd.DataFrame, pd.Series]:
    X, y = load_split(name)
    path = INTERIM / f"candidates_{name}.parquet"
    if not path.exists():
        raise FileNotFoundError(f"{path} yok; önce `python -m src.data.candidates` çalıştırın.")
    cand = pd.read_parquet(path)
    merged = X.reset_index(drop=True).merge(cand, on=ID_COL, how="left", validate="one_to_one")
    if len(merged) != len(X):
        raise ValueError(f"{name}: aday birleştirmede kayıt sayısı değişti")
    return merged, y.reset_index(drop=True)


def candidate_columns(groups: list[str], explicit: list[str] | None = None) -> tuple[list[str], list[str]]:
    cols = list(explicit) if explicit is not None else [c for g in groups for c in CANDIDATE_GROUPS[g]]
    return [c for c in cols if c not in CANDIDATE_CATEGORICAL], [c for c in cols if c in CANDIDATE_CATEGORICAL]


def build_candidate_transformer(num: list[str], cat: list[str]) -> ColumnTransformer | None:
    parts = []
    if num:
        parts.append(("cand_num", SimpleImputer(strategy="median", add_indicator=True), num))
    if cat:
        parts.append(("cand_cat", OneHotEncoder(min_frequency=DEFAULT_MIN_FREQUENCY,
                                                handle_unknown="infrequent_if_exist", sparse_output=False,
                                                dtype=float), cat))
    if not parts:
        return None
    return ColumnTransformer(parts, remainder="drop", verbose_feature_names_out=True).set_output(transform="pandas")


def make_matrices(X_tr, X_a, X_b, groups: list[str], explicit: list[str] | None = None):
    """Temel hat + aday dönüştürücüsü; ikisi de yalnızca verilen eğitim satırlarında fit edilir."""
    pre = build_preprocessor(scale=False, min_frequency=DEFAULT_MIN_FREQUENCY)
    Z = [pre.fit_transform(X_tr), pre.transform(X_a), pre.transform(X_b)]
    num, cat = candidate_columns(groups, explicit)
    ct = build_candidate_transformer(num, cat)
    if ct is not None:
        for c in num:                                   # sayısal olmayan değer gelirse açıkça hata
            for X in (X_tr, X_a, X_b):
                X[c] = pd.to_numeric(X[c], errors="raise")
        C = [ct.fit_transform(X_tr), ct.transform(X_a), ct.transform(X_b)]
        Z = [pd.concat([z.reset_index(drop=True), c.reset_index(drop=True)], axis=1) for z, c in zip(Z, C)]
    # Sızıntı denetimi: modele giren ham sütunlar beyaz liste + aday listesinde olmalı;
    # çıktı adlarında (önek atılarak) yasaklı sütun bulunmamalı.
    assert_no_leakage([*FEATURE_COLS, *num, *cat], allow_candidates=True)
    out_names = [c.split("__", 1)[-1].replace("missingindicator_", "") for c in Z[0].columns]
    leaky = [c for c in out_names if is_leaky(c)]
    if leaky:
        raise ValueError(f"Model girdisinde yasaklı sütun: {leaky}")
    return Z


# ---------------------------------------------------------------------------
# Şekil
# ---------------------------------------------------------------------------
def plot_sets(rows: pd.DataFrame, diffs: dict, path: Path) -> None:
    order = rows["feature_set"].tolist()
    fig, (ax1, ax2) = plt.subplots(1, 2, figsize=(12.5, 0.55 * len(order) + 1.8), sharey=True)
    ys = np.arange(len(order))[::-1]
    color = lambda n: {"S": SERIES["lgbm"], "R": SERIES["xgb"]}.get(n[0], SERIES["lr"])
    for y, n in zip(ys, order):
        r = rows.set_index("feature_set").loc[n]
        ax1.plot(r["valid_A_roc_auc"], y, "o", color=color(n), ms=6)
        ax1.text(r["valid_A_roc_auc"], y, f"  {tr_num(r['valid_A_roc_auc'], 4)}", va="center", fontsize=8,
                 color=INK2)
        if n in diffs:
            d = diffs[n]["roc_auc"]
            ax2.errorbar(d["diff"], y, xerr=[[d["diff"] - d["ci_low"]], [d["ci_high"] - d["diff"]]], fmt="o",
                         color=color(n), ecolor=color(n), capsize=3, ms=6)
            ax2.text(d["ci_high"], y, f"  {d['diff']:+.4f}".replace(".", ","), va="center", fontsize=8,
                     color=INK2)
    ax1.set_yticks(ys, order)
    ax1.xaxis.set_major_formatter(TR_AXIS)
    ax1.set_xlabel("ROC-AUC, doğrulama A (seçim kümesi)")
    ax1.set_title("Değişken kümeleri — seçim (A)")
    ax2.axvline(0, color=MUTED, lw=1, ls="--")
    ax2.xaxis.set_major_formatter(plt.FuncFormatter(lambda v, _: f"{v:+.3f}".replace(".", ",")))
    ax2.set_xlabel(f"ROC-AUC farkı, doğrulama B: küme − {REFERENCE} (eşli, %95 aralık)")
    ax2.set_title("Teyit (B)")
    for ax in (ax1, ax2):
        ax.grid(axis="y", visible=False)
    fig.text(0.01, -0.02, "S: tüm eğitim satırları · R: yalnızca büro verisi kayıtlı eğitim satırları "
             "(2012 ortası–2013) · K: en önemli k aday (tüm satırlar)", fontsize=8, color=MUTED)
    fig.tight_layout()
    fig.savefig(path, dpi=150, bbox_inches="tight"); plt.close(fig)


def plot_importance(imp: pd.DataFrame, title: str, path: Path, top: int = 25) -> None:
    d = imp.nlargest(top, "gain_share").iloc[::-1]
    fig, ax = plt.subplots(figsize=(7.5, 0.3 * top + 1.2))
    colors = [SERIES["xgb"] if f.startswith("cand_") else SERIES["lgbm"] for f in d["feature"]]
    ax.barh(d["feature"], d["gain_share"], color=colors, height=0.7)
    for y, v in enumerate(d["gain_share"]):
        ax.text(v, y, " %" + tr_num(v * 100, 1), va="center", fontsize=7, color=INK2)
    ax.xaxis.set_major_formatter(plt.FuncFormatter(lambda v, _: "%" + f"{v * 100:g}".replace(".", ",")))
    ax.set_xlim(0, d["gain_share"].max() * 1.25)
    ax.grid(axis="y", visible=False)
    ax.set_xlabel("Toplam kazanç payı (turuncu: yeni aday, yeşil: mevcut değişken)")
    ax.set_title(title)
    fig.tight_layout()
    fig.savefig(path, dpi=150, bbox_inches="tight"); plt.close(fig)


# ---------------------------------------------------------------------------
# Ana akış
# ---------------------------------------------------------------------------
def main(n_boot: int, n_jobs: int) -> None:
    OUT.mkdir(parents=True, exist_ok=True)
    FIG_DIR.mkdir(parents=True, exist_ok=True)
    X_tr, y_tr = load_with_candidates("train")
    X_va, y_va = load_with_candidates("valid")
    X_a, y_a, X_b, y_b = split_valid_ab(X_va, y_va)

    # --- Aday kontrolleri (yalnızca eğitim) --------------------------------------
    year = pd.to_datetime(X_tr[DATE_COL]).dt.year
    num_all, _ = candidate_columns(list(CANDIDATE_GROUPS))
    missing = X_tr[num_all + CANDIDATE_CATEGORICAL].isna().groupby(year).mean().T
    missing["valid_2014"] = X_va[num_all + CANDIDATE_CATEGORICAL].isna().mean()
    missing.round(4).to_csv(OUT / "candidate_missing_by_year.csv", encoding="utf-8")
    single = single_feature_auc_check(X_tr[num_all], y_tr, threshold=AUC_LIMIT)
    single["group"] = single["column"].map({c: g for g, cs in CANDIDATE_GROUPS.items() for c in cs})
    single.to_csv(OUT / "candidate_single_auc_train.csv", index=False, encoding="utf-8")
    suspicious = single.loc[single["suspicious"], "column"].tolist()
    if suspicious:
        raise RuntimeError(f"Tek başına ROC-AUC ≥ {AUC_LIMIT} olan aday(lar) (sızıntı şüphesi): {suspicious}")

    bureau_rows = X_tr[BUREAU_MARKER].notna()

    # --- Küme denemeleri -----------------------------------------------------------
    rows, preds_b, importances, members = [], {}, {}, {}

    def run_set(name, groups, row_mode, explicit=None):
        mask = bureau_rows if row_mode == "bureau" else pd.Series(True, index=X_tr.index)
        Ztr, Za, Zb = make_matrices(X_tr[mask].copy(), X_a.copy(), X_b.copy(), groups, explicit)
        t0 = time.perf_counter()
        clf, n_trees, gain = fit_lgbm(Ztr, y_tr[mask], Za, y_a, 1.0, n_jobs)
        secs = time.perf_counter() - t0
        p_a, p_b = clf.predict_proba(Za)[:, 1], clf.predict_proba(Zb)[:, 1]
        preds_b[name] = p_b
        ma, mb = evaluate(y_a, p_a), evaluate(y_b, p_b)
        total = sum(gain.values())
        importances[name] = pd.DataFrame({"feature": list(gain), "gain_share": [g / total for g in gain.values()]})
        num, cat = candidate_columns(groups, explicit)
        members[name] = num + cat
        rows.append({"feature_set": name, "groups": "+".join(groups) or ("top" if explicit else "-"),
                     "train_rows": row_mode, "n_candidates": len(num) + len(cat),
                     "n_train": int(mask.sum()), "n_features": Ztr.shape[1], "n_trees": n_trees,
                     "fit_seconds": round(secs, 1),
                     "valid_A_roc_auc": ma["roc_auc"], "valid_B_roc_auc": mb["roc_auc"],
                     "valid_B_ks": mb["ks"], "valid_B_brier": mb["brier"], "valid_B_ece": mb["ece"],
                     "valid_B_mean_pred": mb["mean_pred"], "valid_B_positive_rate": mb["positive_rate"],
                     "candidate_gain_share": float(sum(g for f, g in gain.items() if f.startswith("cand_")) / total)})
        print(f"{name:32s} eğitim {int(mask.sum()):6d}  aday {len(num) + len(cat):3d}  özellik {Ztr.shape[1]:3d}  "
              f"ağaç {n_trees:4d}  A {ma['roc_auc']:.4f}  B {mb['roc_auc']:.4f}")

    for name, groups, row_mode in FEATURE_SETS:
        run_set(name, groups, row_mode)
    # Kompakt kümeler: S2 modelinin kazancına göre en önemli k aday (sıralama eğitimde öğrenilen modelden)
    ranking = candidate_ranking(importances[RANK_SOURCE])
    ranking.to_csv(OUT / "candidate_ranking.csv", index=False, encoding="utf-8")
    for k in TOP_K:
        run_set(f"K{k:02d}_top", [], "all", explicit=ranking["column"].head(k).tolist())
    tab = pd.DataFrame(rows)
    tab.to_csv(OUT / "feature_set_comparison.csv", index=False, encoding="utf-8")

    two = {"roc_auc": roc_auc, "ks": ks_statistic}
    diffs = {n: paired_bootstrap_diff(y_b, preds_b[n], preds_b[REFERENCE], two, n_boot=n_boot,
                                      random_state=RANDOM_STATE)
             for n in preds_b if n != REFERENCE}
    # Dönem kontrolü: aynı (büro) satırlarda değişken etkisi
    diffs_rows = {n: paired_bootstrap_diff(y_b, preds_b[n], preds_b["R0_base_bureau_rows"], two, n_boot=n_boot,
                                           random_state=RANDOM_STATE)
                  for n in ("R2_history_bureau_bureau_rows", "R3_all_bureau_rows")}
    # Tam büro kümesine göre: eyalet ve kompakt kümeler ne kaybettiriyor / kazandırıyor
    diffs_vs_s2 = {n: paired_bootstrap_diff(y_b, preds_b[n], preds_b[RANK_SOURCE], two, n_boot=n_boot,
                                            random_state=RANDOM_STATE)
                   for n in ["S3_all", *[f"K{k:02d}_top" for k in TOP_K]]}

    selected = tab.loc[tab["valid_A_roc_auc"].idxmax(), "feature_set"]
    sel_imp = importances[selected].sort_values("gain_share", ascending=False)
    sel_imp.to_csv(OUT / "importance_selected_set.csv", index=False, encoding="utf-8")
    plot_sets(tab, diffs, FIG_DIR / "feature_sets.png")
    plot_importance(sel_imp, f"Özellik önemi — {selected} (LightGBM)", FIG_DIR / "importance_candidates.png")

    report = {
        "task": "T5.2 Ek değişken denemeleri (analiz)",
        "git_commit": git_commit(),
        "versions": {"sklearn": sklearn.__version__, "lightgbm": lgb.__version__},
        "data": {"n_train": len(y_tr), "n_train_bureau_rows": int(bureau_rows.sum()), "n_valid_A": len(y_a),
                 "n_valid_B": len(y_b), "test_set_opened": False},
        "setup": {"model": "LightGBM, T4.1 sabit parametreleri", "params": LGBM_PARAMS, "scale_pos_weight": 1.0,
                  "early_stopping_set": "valid_A", "selection_set": "valid_A", "confirmation_set": "valid_B",
                  "candidate_preprocessing": "sayısal: eğitim medyanı + eksiklik göstergesi; addr_state: one-hot "
                                             f"(min_frequency={DEFAULT_MIN_FREQUENCY})",
                  "single_feature_auc_limit": AUC_LIMIT, "n_boot": n_boot, "random_state": RANDOM_STATE,
                  "bureau_rows_definition": f"{BUREAU_MARKER} kayıtlı eğitim satırları"},
        "single_feature_auc_max": float(single["auc"].max()) if len(single) else None,
        "suspicious_candidates": suspicious,
        "feature_sets": tab.to_dict(orient="records"),
        "valid_B_paired_diff_vs_S0": diffs,
        "valid_B_paired_diff_vs_R0_same_rows": diffs_rows,
        "valid_B_paired_diff_vs_S2": diffs_vs_s2,
        "candidate_ranking_source": RANK_SOURCE,
        "set_members": members,
        "selected_by_valid_A": selected,
        "notes": [
            "Küme seçimi A'da yapıldı; A aynı zamanda erken durdurma kümesi olduğu için A değerleri iyimserdir.",
            "Büro grubu 2012 ortasından önce kayıtlı değildir; S kümelerinde eski satırlar medyanla doldurulur, "
            "R kümeleri yalnızca kayıtlı satırlarla eğitilir.",
            "Bu bir analizdir: FEATURE_COLS, ana model ve arka uç değişmedi.",
        ],
        "outputs": {"comparison": "reports/features/feature_set_comparison.csv",
                    "single_auc": "reports/features/candidate_single_auc_train.csv",
                    "missing_by_year": "reports/features/candidate_missing_by_year.csv",
                    "importance": "reports/features/importance_selected_set.csv",
                    "figures": ["reports/figures/feature_sets.png", "reports/figures/importance_candidates.png"]},
    }
    (OUT / "feature_selection.json").write_text(json.dumps(report, indent=2, ensure_ascii=False), encoding="utf-8")

    print("\nTek başına ROC-AUC (eğitim), en yüksek 8:")
    print(single.head(8).to_string(index=False))
    print("\nB'de fark (küme − S0):")
    for n, d in diffs.items():
        r = d["roc_auc"]
        print(f"  {n:32s} {r['diff']:+.4f}  %95 [{r['ci_low']:+.4f}, {r['ci_high']:+.4f}]")
    print("Aynı satırlarda (− R0):")
    for n, d in diffs_rows.items():
        r = d["roc_auc"]
        print(f"  {n:32s} {r['diff']:+.4f}  %95 [{r['ci_low']:+.4f}, {r['ci_high']:+.4f}]")
    print(f"Tam büro kümesine göre (− {RANK_SOURCE}):")
    for n, d in diffs_vs_s2.items():
        r = d["roc_auc"]
        print(f"  {n:32s} {r['diff']:+.4f}  %95 [{r['ci_low']:+.4f}, {r['ci_high']:+.4f}]")
    print("En önemli 20 aday:", ", ".join(ranking["column"].head(20)))
    print(f"A'ya göre seçilen küme: {selected}")


if __name__ == "__main__":
    ap = argparse.ArgumentParser(description="KrediLens T5.2 ek değişken denemeleri")
    ap.add_argument("--n-boot", type=int, default=1000)
    ap.add_argument("--n-jobs", type=int, default=4)
    a = ap.parse_args()
    main(a.n_boot, a.n_jobs)
