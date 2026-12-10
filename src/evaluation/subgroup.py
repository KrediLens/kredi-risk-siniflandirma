"""KrediLens — T8.1 alt grup analizi: dondurulmuş model ve eşiklerle 2014 doğrulama kümesi.

Yöntem (CLAUDE.md T8.1; Hafta 8 raporundan yalnızca yöntem alındı, sayıları kullanılmadı):
  - Model ve eşikler dondurulmuştur (model kartı; dosya SHA-256'sı denetlenir). Hiçbir şey seçilmez, uydurulmaz,
    düzeltilmez: bulunan zayıflık yalnızca raporlanır (gruba özel kalibrasyon vb. YOK).
  - Alt gruplar üç boyutta:
      kredi amacı: doğrulamada MIN_PURPOSE_N'den az kaydı olan amaçlar tek "diğer" satırında toplanır
        (Lending Club'ın kendi "other" amacı ayrı satırdır);
      yıllık gelir ve kredi tutarı: üçte birlik dilimler. Sınırlar YALNIZCA EĞİTİM kümesinden (2007–2013)
        hesaplanır, en yakın 1.000 $'a yuvarlanır ve doğrulamaya bakılmadan sabitlenir. Aralıklar alttan kapalı:
        [alt, üst).
  - Her alt grupta: kayıt sayısı; ROC-AUC + %95 aralık; gözlenen batık oranı + %95 aralık; ortalama kalibre tahmin.
    Ortalama tahmin, gözlenen oranın %95 aralığının dışındaysa "anlamlı fark" (kalibrasyon). Düşük / Orta / Yüksek
    grupların batık oranları ve Yüksek/Düşük oranı + %95 aralık (H5 her alt grupta; ölçüt ≥ 3).
  - Aralıklar: 1.000 yeniden örnekleme, yüzdelik %95, random_state=42 (her alt grupta aynı tohum; bütün ölçütler aynı
    örneklemleri kullanır, metrics.bootstrap_ci).
  - Dikkat: 2014 tamamen dış veri değildir. Ocak–Haziran (A) Platt kalibratörünün uydurulduğu kısımdır; Temmuz–Aralık
    (B) eşiklerin seçildiği kısımdır. Genel kalibrasyon düzeyi A'da örneklem içidir; alt gruplar arasındaki göreli
    farklar yine de bilgi verir. Kesin değerlendirme testte yapılabilir (bu betik testi açmaz).
Test kümesi açılmaz: veri yalnızca load_split("train") (sınırlar) ve load_split("valid") ile okunur.

Kullanım:
    python -m src.evaluation.subgroup [--n-boot 1000]
"""
from __future__ import annotations

import argparse
import json
import time
from datetime import date
from pathlib import Path

import matplotlib.pyplot as plt
import numpy as np
import pandas as pd

from src.evaluation.metrics import bootstrap_ci, roc_auc
from src.evaluation.profit import GROUPS, group_table, load_model
from src.models.calibrate import MODEL_CARD_JSON
from src.models.preprocessing import PROJECT_ROOT, SPLIT_PATHS, load_split
from src.models.train_gbm import REPORTS, git_commit
from src.reporting import style as S

RANDOM_STATE = 42
ALPHA = 0.05
MIN_PURPOSE_N = 1000          # CLAUDE.md T8.1: doğrulamada bundan az kaydı olan amaçlar "diğer"de birleşir
ROUND_TO = 1000.0             # gelir / tutar sınırları en yakın 1.000 $'a yuvarlanır
H5_REQUIRED = 3.0
OTHER_LABEL = "diğer (< 1.000 kayıt)"
DIMENSIONS = {"purpose": "Kredi amacı", "annual_inc": "Yıllık gelir", "loan_amnt": "Kredi tutarı"}
STABILITY_JSON = REPORTS / "stability_metrics.json"
OUT_JSON = REPORTS / "subgroup_metrics.json"
OUT_CSV = REPORTS / "tables" / "subgroup.csv"
OUT_FIG = REPORTS / "figures" / "subgroup_calibration.png"
OUT_FIG_AUC = REPORTS / "figures" / "subgroup_roc_auc.png"
CHECK_TOL = 1e-9


# ---------------------------------------------------------------------------
# Alt grup tanımları
# ---------------------------------------------------------------------------
def tercile_bounds(train_values, round_to: float = ROUND_TO) -> dict:
    """Eğitimin üçte birlik dilimleri (ham ve yuvarlanmış). Yalnızca eğitim değerleriyle çağrılır."""
    v = pd.to_numeric(pd.Series(train_values), errors="coerce").dropna().to_numpy(float)
    raw = np.quantile(v, [1 / 3, 2 / 3])
    rounded = np.round(raw / round_to) * round_to
    if not rounded[0] < rounded[1]:
        raise ValueError(f"Yuvarlanmış sınırlar sıralı değil: {rounded}")
    shares = [float((v < rounded[0]).mean()), float(((v >= rounded[0]) & (v < rounded[1])).mean()),
              float((v >= rounded[1]).mean())]
    return {"raw": [float(x) for x in raw], "rounded": [float(x) for x in rounded], "round_to": round_to,
            "train_shares": shares}


def _money(v: float) -> str:
    return S.thousands(v) + " $"


def tercile_labels(b: list[float]) -> list[str]:
    return [f"< {_money(b[0])}", f"{_money(b[0])} – {_money(b[1])}", f"≥ {_money(b[1])}"]


def assign_tercile(values, bounds: list[float]) -> np.ndarray:
    """[−∞, b1) → 0, [b1, b2) → 1, [b2, ∞) → 2 etiketleri (tercile_labels sırasıyla)."""
    v = np.asarray(pd.to_numeric(pd.Series(values), errors="coerce"), float)
    if np.isnan(v).any():
        raise ValueError("Dilim atanacak değerlerde eksik var")
    labels = np.array(tercile_labels(bounds), dtype=object)
    return labels[np.searchsorted(np.asarray(bounds), v, side="right")]


def purpose_groups(purpose, min_n: int = MIN_PURPOSE_N) -> tuple[np.ndarray, list[str]]:
    """Az kayıtlı amaçları OTHER_LABEL'da birleştirir. Dönüş: (etiketler, birleştirilen amaçlar)."""
    s = pd.Series(purpose).astype(str)
    counts = s.value_counts()
    small = sorted(counts[counts < min_n].index)
    return s.where(~s.isin(small), OTHER_LABEL).to_numpy(object), small


# ---------------------------------------------------------------------------
# Ölçütler
# ---------------------------------------------------------------------------
def _h5_ratio(low: float, high: float):
    def f(y, p):
        lo, hi = y[p < low], y[p >= high]
        if len(lo) == 0 or len(hi) == 0 or lo.mean() == 0:
            return np.nan
        return float(hi.mean() / lo.mean())
    return f


def subgroup_row(y, p, amount, low: float, high: float, n_boot: int = 1000,
                 random_state: int = RANDOM_STATE) -> dict:
    """Tek alt grubun ölçütleri. Bütün aralıklar aynı yeniden örneklemlerden."""
    y = np.asarray(y).astype(int)
    p = np.asarray(p, float)
    fns = {"roc_auc": roc_auc, "default_rate": lambda yy, pp: float(yy.mean()), "h5_ratio": _h5_ratio(low, high)}
    ci = bootstrap_ci(y, p, fns, n_boot=n_boot, alpha=ALPHA, random_state=random_state)
    tab = group_table(y, p, amount, low, high).set_index("group")
    mean_pred = float(p.mean())
    obs = ci["default_rate"]
    row = {
        "n": int(len(y)), "n_default": int(y.sum()),
        "default_rate": obs["value"], "default_rate_ci_low": obs["ci_low"], "default_rate_ci_high": obs["ci_high"],
        "mean_pred": mean_pred, "calibration_gap": mean_pred - obs["value"],
        "calibration_significant": bool(mean_pred < obs["ci_low"] or mean_pred > obs["ci_high"]),
        "roc_auc": ci["roc_auc"]["value"], "roc_auc_ci_low": ci["roc_auc"]["ci_low"],
        "roc_auc_ci_high": ci["roc_auc"]["ci_high"], "n_boot": int(ci["roc_auc"]["n_boot"]),
    }
    for g in GROUPS:
        row[f"n_{g}"] = int(tab.loc[g, "n"])
        row[f"share_{g}"] = float(tab.loc[g, "share"])
        row[f"default_rate_{g}"] = float(tab.loc[g, "observed_default_rate"])
    h5 = ci["h5_ratio"]
    row.update({"h5_ratio": h5["value"], "h5_ratio_ci_low": h5["ci_low"], "h5_ratio_ci_high": h5["ci_high"],
                "h5_met": bool(h5["value"] >= H5_REQUIRED),
                "h5_ci_entirely_at_or_above": bool(h5["ci_low"] >= H5_REQUIRED)})
    return row


def evaluate_subgroups(df: pd.DataFrame, low: float, high: float, n_boot: int = 1000,
                       random_state: int = RANDOM_STATE) -> pd.DataFrame:
    """df sütunları: y, p, amount ve DIMENSIONS anahtarlarıyla alt grup etiketleri."""
    rows = []
    for dim in DIMENSIONS:
        order = df.groupby(dim, sort=False).size()
        if dim == "purpose":                    # büyükten küçüğe, "diğer" en sonda
            order = order.sort_values(ascending=False)
            order = pd.concat([order.drop(OTHER_LABEL, errors="ignore"), order.reindex([OTHER_LABEL]).dropna()])
        else:
            order = order.reindex([lab for lab in df.attrs["tercile_labels"][dim] if lab in order.index])
        for lab in order.index:
            part = df[df[dim] == lab]
            rows.append({"dimension": dim, "dimension_label": DIMENSIONS[dim], "subgroup": lab,
                         "share": len(part) / len(df),
                         **subgroup_row(part["y"], part["p"], part["amount"], low, high, n_boot, random_state)})
    out = pd.DataFrame(rows)
    overall = roc_auc(df["y"], df["p"])
    out["auc_ci_below_overall"] = out["roc_auc_ci_high"] < overall     # bilgi: alt grup aralığı genelin altında
    out["auc_ci_above_overall"] = out["roc_auc_ci_low"] > overall
    return out


# ---------------------------------------------------------------------------
# Veri
# ---------------------------------------------------------------------------
def build_frame(model, bounds: dict) -> tuple[pd.DataFrame, list[str]]:
    X, y = load_split("valid")
    purpose, merged = purpose_groups(X["purpose"])
    df = pd.DataFrame({
        "y": y.to_numpy().astype(int), "p": model.predict_proba(X)[:, 1],
        "amount": pd.to_numeric(X["loan_amnt"], errors="coerce").to_numpy(float),
        "purpose": purpose,
        "annual_inc": assign_tercile(X["annual_inc"], bounds["annual_inc"]["rounded"]),
        "loan_amnt": assign_tercile(X["loan_amnt"], bounds["loan_amnt"]["rounded"]),
    })
    df.attrs["tercile_labels"] = {c: tercile_labels(bounds[c]["rounded"]) for c in ("annual_inc", "loan_amnt")}
    return df, merged


def consistency_check(df: pd.DataFrame, tab: pd.DataFrame) -> dict:
    """Her boyutta alt gruplar bütün kümeyi örter; genel ROC-AUC T7.1'deki 2014 değeriyle aynı olmalı."""
    sums = {d: int(tab.loc[tab["dimension"] == d, "n"].sum()) for d in DIMENSIONS}
    overall = roc_auc(df["y"], df["p"])
    out = {"n_valid": int(len(df)), "n_by_dimension": sums, "covers_all": all(v == len(df) for v in sums.values()),
           "overall_roc_auc": overall}
    if STABILITY_JSON.exists():
        ref = json.loads(STABILITY_JSON.read_text(encoding="utf-8"))["overall_2014"]["roc_auc"]
        out.update({"stability_overall_roc_auc": ref, "matches_stability": bool(abs(ref - overall) <= CHECK_TOL)})
    return out


# ---------------------------------------------------------------------------
# Şekiller (final şekillerle aynı stil: src/reporting/style.py)
# ---------------------------------------------------------------------------
def _panels(tab: pd.DataFrame):
    dims = list(DIMENSIONS)
    heights = [max(len(tab[tab["dimension"] == d]), 1) + 1.2 for d in dims]
    fig, axes = plt.subplots(len(dims), 1, figsize=(8.5, 0.32 * sum(heights) + 1.2),
                             gridspec_kw={"height_ratios": heights}, sharex=True)
    return dims, fig, axes


def plot_calibration(tab: pd.DataFrame, path: Path) -> None:
    S.apply()
    dims, fig, axes = _panels(tab)
    for ax, d in zip(axes, dims):
        t = tab[tab["dimension"] == d].reset_index(drop=True)[::-1].reset_index(drop=True)
        for i, r in t.iterrows():
            ax.plot([r["default_rate_ci_low"], r["default_rate_ci_high"]], [i, i], color=S.MODEL, lw=2,
                    solid_capstyle="round")
            ax.plot(r["default_rate"], i, "o", color=S.MODEL, ms=7, mec=S.SURFACE, mew=1.5)
            ax.plot(r["mean_pred"], i, "D", color=S.INK, ms=5)
            if r["calibration_significant"]:
                ax.annotate(f"anlamlı fark ({'+' if r['calibration_gap'] > 0 else '−'}"
                            f"{S.num(abs(100 * r['calibration_gap']), 1)} puan)",
                            (max(r["default_rate_ci_high"], r["mean_pred"]), i), xytext=(8, 0),
                            textcoords="offset points", va="center", fontsize=8, color=S.INK2)
        ax.set_yticks(range(len(t)), [f"{s}  (n={S.thousands(n)})" for s, n in zip(t["subgroup"], t["n"])],
                      fontsize=8.5)
        ax.set_ylim(-0.7, len(t) - 0.3)
        ax.grid(axis="y", visible=False)
        ax.set_title(DIMENSIONS[d], fontsize=10)
    axes[-1].xaxis.set_major_formatter(S.AXIS_PCT)
    axes[-1].set_xlabel("Batık oranı")
    lo = float(min(tab["default_rate_ci_low"].min(), tab["mean_pred"].min()))
    hi = float(max(tab["default_rate_ci_high"].max(), tab["mean_pred"].max()))
    axes[-1].set_xlim(max(0, lo - 0.02), hi + 0.09)
    fig.suptitle("Alt gruplarda kalibrasyon: gözlenen batık oranı (%95 aralık) ve ortalama tahmin",
                 x=0.01, ha="left", fontsize=11, fontweight="bold")
    S.finish(fig, path, "Doğrulama 2014 · mavi nokta/çizgi: gözlenen oran ve %95 aralık, siyah eşkenar dörtgen: "
                        "ortalama kalibre tahmin", "reports/tables/subgroup.csv")


def plot_auc(tab: pd.DataFrame, overall: float, path: Path) -> None:
    S.apply()
    dims, fig, axes = _panels(tab)
    for ax, d in zip(axes, dims):
        t = tab[tab["dimension"] == d].reset_index(drop=True)[::-1].reset_index(drop=True)
        for i, r in t.iterrows():
            ax.plot([r["roc_auc_ci_low"], r["roc_auc_ci_high"]], [i, i], color=S.MODEL, lw=2,
                    solid_capstyle="round")
            ax.plot(r["roc_auc"], i, "o", color=S.MODEL, ms=7, mec=S.SURFACE, mew=1.5)
            if r["auc_ci_below_overall"]:
                ax.annotate(f"{S.num(r['roc_auc'])} · genelin altında", (r["roc_auc_ci_low"], i), xytext=(-8, 0),
                            textcoords="offset points", ha="right", va="center", fontsize=8, color=S.INK2)
        ax.axvline(overall, color=S.INK2, lw=1)
        ax.set_yticks(range(len(t)), [f"{s}  (n={S.thousands(n)})" for s, n in zip(t["subgroup"], t["n"])],
                      fontsize=8.5)
        ax.set_ylim(-0.7, len(t) - 0.3)
        ax.grid(axis="y", visible=False)
        ax.set_title(DIMENSIONS[d], fontsize=10)
    axes[0].annotate(f"2014 geneli {S.num(overall)}", (overall, axes[0].get_ylim()[1]), xytext=(4, -10),
                     textcoords="offset points", fontsize=8.5, color=S.INK2)
    axes[-1].xaxis.set_major_formatter(S.AXIS_NUM)
    axes[-1].set_xlabel("ROC-AUC (nokta ve %95 aralık)")
    fig.suptitle("Alt gruplarda ayırt etme gücü", x=0.01, ha="left", fontsize=11, fontweight="bold")
    axes[-1].set_xlim(float(tab["roc_auc_ci_low"].min()) - 0.06, float(tab["roc_auc_ci_high"].max()) + 0.01)
    S.finish(fig, path, "Doğrulama 2014 · \"genelin altında\": %95 aralığın üst ucu 2014 genelinin altında",
             "reports/tables/subgroup.csv")


# ---------------------------------------------------------------------------
# Çalıştırma
# ---------------------------------------------------------------------------
def main(card_path: Path, n_boot: int) -> None:
    t0 = time.time()
    model, card, sha = load_model(card_path)
    th = card.get("thresholds") or {}
    if "low" not in th or "high" not in th:
        raise RuntimeError("Model kartında eşik yok (T5.3).")
    low, high = float(th["low"]), float(th["high"])

    X_tr, _ = load_split("train")                          # yalnızca dilim sınırları için
    bounds = {c: tercile_bounds(X_tr[c]) for c in ("annual_inc", "loan_amnt")}
    del X_tr

    df, merged = build_frame(model, bounds)
    tab = evaluate_subgroups(df, low, high, n_boot=n_boot, random_state=RANDOM_STATE)
    check = consistency_check(df, tab)
    if not check["covers_all"] or check.get("matches_stability") is False:
        raise RuntimeError(f"Tutarlılık denetimi başarısız: {check}")

    OUT_CSV.parent.mkdir(parents=True, exist_ok=True)
    tab.to_csv(OUT_CSV, index=False, encoding="utf-8")
    plot_calibration(tab, OUT_FIG)
    plot_auc(tab, check["overall_roc_auc"], OUT_FIG_AUC)

    flagged = tab[tab["calibration_significant"]]
    rep = {
        "task": "T8.1 Alt grup analizi: dondurulmuş model, doğrulama 2014",
        "git_commit": git_commit(), "generated_on": date.today().isoformat(),
        "model": {"version": card["model_version"], "file": card["model_file"], "sha256": sha,
                  "freeze_manifest_sha256": (card.get("frozen") or {}).get("manifest_sha256")},
        "frozen_thresholds": {"low": low, "high": high},
        "data": {"bounds_from": str(SPLIT_PATHS["train"]), "evaluated_on": str(SPLIT_PATHS["valid"]),
                 "test_set_opened": False},
        "protocol": {
            "purpose": f"Doğrulamada {MIN_PURPOSE_N}'den az kaydı olan amaçlar '{OTHER_LABEL}' satırında",
            "terciles": "Eğitimin 1/3 ve 2/3 dilimleri, en yakın 1.000 $'a yuvarlanmış; aralıklar [alt, üst)",
            "ci": f"yüzdelik %95, {n_boot} yeniden örneklem, random_state={RANDOM_STATE} (her alt grupta aynı tohum)",
            "calibration_rule": "ortalama kalibre tahmin gözlenen oranın %95 aralığı dışında → anlamlı fark",
            "h5": f"Yüksek/Düşük gözlenen batık oranı ≥ {H5_REQUIRED} (nokta); aralık bilgi olarak",
            "groups": "p < low → Düşük; p < high → Orta; değilse Yüksek",
            "no_fix": "Bulunan zayıflık düzeltilmez (gruba özel kalibrasyon yok); yalnızca raporlanır",
        },
        "bounds": bounds,
        "purposes_merged_into_other": merged,
        "consistency_check": check,
        "summary": {
            "n_subgroups": int(len(tab)),
            "calibration_significant": flagged[["dimension", "subgroup", "n", "default_rate", "mean_pred",
                                                "calibration_gap"]].to_dict(orient="records"),
            "auc_ci_below_overall": tab.loc[tab["auc_ci_below_overall"], ["dimension", "subgroup", "roc_auc",
                                                                         "roc_auc_ci_high"]].to_dict("records"),
            "auc_ci_above_overall": tab.loc[tab["auc_ci_above_overall"], ["dimension", "subgroup", "roc_auc",
                                                                         "roc_auc_ci_low"]].to_dict("records"),
            "roc_auc_range": [float(tab["roc_auc"].min()), float(tab["roc_auc"].max())],
            "h5_not_met": tab.loc[~tab["h5_met"], ["dimension", "subgroup", "h5_ratio"]].to_dict("records"),
            "h5_ci_low_below_3": tab.loc[~tab["h5_ci_entirely_at_or_above"],
                                         ["dimension", "subgroup", "h5_ratio", "h5_ratio_ci_low"]].to_dict("records"),
        },
        "subgroups": tab.to_dict(orient="records"),
        "notes": [
            "2014 tamamen dış veri değildir: Ocak–Haziran'da Platt kalibratörü uyduruldu, Temmuz–Aralık'ta eşikler "
            "seçildi. Genel kalibrasyon düzeyi bu yüzden iyimserdir; alt gruplar arası göreli farklar bilgi verir.",
            "auc_ci_below/above_overall bilgi içindir: alt grup ile genel değer aynı kayıtları paylaşır, bağımsız "
            "bir sınama değildir.",
            "Büyük alt gruplarda aralıklar dar olduğundan küçük kalibrasyon farkları da 'anlamlı' çıkar; pratik "
            "büyüklük için calibration_gap (oran farkı) birlikte okunmalıdır.",
        ],
        "outputs": {"table": str(OUT_CSV.relative_to(PROJECT_ROOT)), "figures": [
            str(OUT_FIG.relative_to(PROJECT_ROOT)), str(OUT_FIG_AUC.relative_to(PROJECT_ROOT))]},
        "seconds": round(time.time() - t0, 1),
    }
    OUT_JSON.write_text(json.dumps(rep, indent=2, ensure_ascii=False, default=float), encoding="utf-8")
    print(f"{len(tab)} alt grup · anlamlı kalibrasyon farkı: {len(flagged)} · "
          f"ROC-AUC {tab['roc_auc'].min():.4f}–{tab['roc_auc'].max():.4f} · {rep['seconds']} sn")


if __name__ == "__main__":
    ap = argparse.ArgumentParser(description="KrediLens T8.1 alt grup analizi")
    ap.add_argument("--card", type=Path, default=MODEL_CARD_JSON)
    ap.add_argument("--n-boot", type=int, default=1000)
    a = ap.parse_args()
    main(a.card, a.n_boot)
