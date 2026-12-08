"""KrediLens — T7.2 nüfus kararlılık endeksi (PSI): skor ve değişkenler.

Yöntem (CLAUDE.md T7.2; T9.3'te 2015 skor PSI'ı için aynı fonksiyonlar ve aynı referans kutuları kullanılır):
  - PSI = Σ (g − r) · ln(g / r); r = referans kutu payı, g = güncel kutu payı. Boş kutuda pay EPS'ye yükseltilir.
  - Kutular YALNIZCA referanstan öğrenilir:
      sayısal, referansta ≤ N_BINS farklı değer → her değer bir kutu (referansta görülmemiş değerler ayrı kutu);
      sayısal, daha çok farklı değer → referansın 10'luk dilimleri (yinelenen sınırlar birleşir), (−∞, e1], ..., (ek, ∞);
      kategorik → referanstaki seviyeler (görülmemiş seviyeler ayrı kutu);
      eksik değer her zaman ayrı kutu.
  - Skor PSI'ı: dondurulmuş model (SHA denetimli) kalibre olasılığı; referans 2014 Ç1, karşılaştırılan Ç2–Ç4.
    Ç1 kutu sınırları JSON'a yazılır (T9.3'te 2015 aynı sınırlarla ölçülür).
  - Değişken PSI'ı: referans eğitim kümesi (2007–2013); karşılaştırılan 2014 tamamı ve her çeyreği. Değişkenler
    modelin gördüğü biçimdedir: FeatureDeriver çıktısı (öğrenilen parametresi yok; ham tarih yerine hesap yaşı
    gibi) + 20 büro alanı. Ölçekleme/doldurma öncesi; eksikler "eksik" kutusunda kalır.
  - Uyarı sınırı 0,10 (CLAUDE.md'de sabit; veriden seçilmez). Hiçbir model, eşik ya da kalibratör değişmez.
Test kümesi açılmaz: veri yalnızca load_split("train") ve load_split("valid") ile okunur.

Kullanım:
    python -m src.evaluation.psi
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

from src.data.leakage import BUREAU_FEATURE_COLS, DATE_COL
from src.evaluation.profit import load_model
from src.evaluation.stability import QUARTER_PART, QUARTERS, assign_quarter
from src.models.calibrate import MODEL_CARD_JSON
from src.models.preprocessing import CATEGORICAL_COLS, PROJECT_ROOT, FeatureDeriver, load_split
from src.models.train_gbm import FIG_DIR, INK2, MUTED, REPORTS, TAB_DIR, TR_AXIS, git_commit, tr_num

N_BINS = 10
EPS = 1e-4
WARN = 0.10
MISSING, UNSEEN = "eksik", "görülmemiş"
SCORE_REF, SCORE_CUR = "Ç1", ["Ç2", "Ç3", "Ç4"]
C_OK, C_WARN = MUTED, "#d6453d"
OUT_JSON = REPORTS / "psi_metrics.json"
OUT_SCORE = TAB_DIR / "psi_score.csv"
OUT_SCORE_BINS = TAB_DIR / "psi_score_bins.csv"
OUT_FEATURES = TAB_DIR / "psi_features.csv"
OUT_FIG_SCORE = FIG_DIR / "psi_score.png"
OUT_FIG_FEATURES = FIG_DIR / "psi_features.png"


# ---------------------------------------------------------------------------
# Kutulama ve PSI
# ---------------------------------------------------------------------------
def fit_bins(ref, categorical: bool = False, n_bins: int = N_BINS) -> dict:
    """Referanstan kutu tanımı (JSON'a yazılabilir sözlük)."""
    s = pd.Series(ref)
    if categorical:
        levels = sorted(s.dropna().astype(str).unique().tolist())
        return {"kind": "categorical", "levels": levels}
    x = pd.to_numeric(s, errors="coerce").dropna().to_numpy(float)
    if len(x) == 0:
        raise ValueError("Referansta eksik olmayan değer yok")
    values = np.unique(x)
    if len(values) <= n_bins:
        return {"kind": "values", "values": values.tolist()}
    edges = np.unique(np.quantile(x, np.arange(1, n_bins) / n_bins))
    return {"kind": "edges", "edges": edges.tolist()}


def bin_labels(binning: dict) -> list[str]:
    k = binning["kind"]
    if k == "categorical":
        core = list(binning["levels"])
    elif k == "values":
        core = [f"{v:g}" for v in binning["values"]]
    else:
        e = binning["edges"]
        core = ([f"≤ {e[0]:.6g}"] + [f"({a:.6g}; {b:.6g}]" for a, b in zip(e[:-1], e[1:])]
                + [f"> {e[-1]:.6g}"])
    extra = [UNSEEN] if k in ("categorical", "values") else []
    return core + extra + [MISSING]


def bin_counts(values, binning: dict) -> np.ndarray:
    """Kutu sayıları; sıra bin_labels ile aynı."""
    s = pd.Series(values).reset_index(drop=True)
    k = binning["kind"]
    if k == "categorical":
        miss = s.isna().to_numpy()
        txt = s.astype(str)
        idx = pd.Series(range(len(binning["levels"])), index=binning["levels"])
        pos = txt.map(idx).to_numpy()
        n_core = len(binning["levels"])
        code = np.where(miss, n_core + 1, np.where(pd.isna(pos), n_core, pos)).astype(int)
        return np.bincount(code, minlength=n_core + 2)
    x = pd.to_numeric(s, errors="coerce").to_numpy(float)
    miss = np.isnan(x)
    if k == "values":
        vals = np.asarray(binning["values"], float)
        n_core = len(vals)
        j = np.searchsorted(vals, x)
        hit = (~miss) & (j < n_core) & (vals[np.minimum(j, n_core - 1)] == x)
        code = np.where(miss, n_core + 1, np.where(hit, j, n_core)).astype(int)
        return np.bincount(code, minlength=n_core + 2)
    edges = np.asarray(binning["edges"], float)
    n_core = len(edges) + 1
    j = np.searchsorted(edges, x, side="left")       # x ≤ e1 → 0, e1 < x ≤ e2 → 1, ...
    code = np.where(miss, n_core, j).astype(int)
    return np.bincount(code, minlength=n_core + 1)


def psi_from_counts(ref_counts, cur_counts, eps: float = EPS) -> tuple[float, np.ndarray]:
    """PSI ve kutu katkıları. Paylar EPS'nin altına düşmez."""
    r = np.asarray(ref_counts, float)
    g = np.asarray(cur_counts, float)
    if r.sum() == 0 or g.sum() == 0:
        raise ValueError("Boş referans ya da güncel küme")
    r = np.maximum(r / r.sum(), eps)
    g = np.maximum(g / g.sum(), eps)
    contrib = (g - r) * np.log(g / r)
    return float(contrib.sum()), contrib


def psi_table(ref, cur, binning: dict, eps: float = EPS) -> tuple[float, pd.DataFrame]:
    """Tek karşılaştırma: PSI ve kutu tablosu (referans/güncel sayı ve pay, katkı)."""
    rc, gc = bin_counts(ref, binning), bin_counts(cur, binning)
    value, contrib = psi_from_counts(rc, gc, eps)
    tab = pd.DataFrame({"bin": bin_labels(binning), "ref_n": rc, "ref_share": rc / rc.sum(),
                        "cur_n": gc, "cur_share": gc / gc.sum(), "contribution": contrib})
    return value, tab


def psi_observed(ref, cur, binning: dict, eps: float = EPS) -> float:
    """Ek bilgi: eksik kutusu dışarıda bırakılarak (gözlenen değerlerin payları yeniden ölçeklenir) PSI.
    Eksiklik oranındaki değişimi değer dağılımındaki kaymadan ayırmak için."""
    rc, gc = bin_counts(ref, binning)[:-1], bin_counts(cur, binning)[:-1]
    if rc.sum() == 0 or gc.sum() == 0:
        return float("nan")
    return psi_from_counts(rc, gc, eps)[0]


# ---------------------------------------------------------------------------
# Skor ve değişken PSI'ı
# ---------------------------------------------------------------------------
def score_psi(p, quarter, ref_q: str = SCORE_REF, cur_qs=tuple(SCORE_CUR)) -> tuple[pd.DataFrame, pd.DataFrame, dict]:
    p = np.asarray(p, float)
    quarter = np.asarray(quarter)
    ref = p[quarter == ref_q]
    binning = fit_bins(ref)
    rows, tabs = [], []
    for q in cur_qs:
        cur = p[quarter == q]
        v, tab = psi_table(ref, cur, binning)
        rows.append({"reference": ref_q, "current": q, "valid_part": QUARTER_PART.get(q), "n_ref": int(len(ref)),
                     "n_cur": int(len(cur)), "psi": v, "warn": bool(v >= WARN)})
        tabs.append(tab.assign(reference=ref_q, current=q))
    bins = pd.concat(tabs, ignore_index=True)
    bins = bins[["reference", "current", *[c for c in bins.columns if c not in ("reference", "current")]]]
    return pd.DataFrame(rows), bins, binning


def feature_psi(ref_df: pd.DataFrame, cur_df: pd.DataFrame, cur_quarter, categorical=CATEGORICAL_COLS
                ) -> tuple[pd.DataFrame, dict]:
    """Her değişken: referans (eğitim) kutuları; güncel 2014 tamamı ve her çeyrek."""
    cur_quarter = np.asarray(cur_quarter)
    rows, binnings = [], {}
    for col in ref_df.columns:
        cat = col in categorical
        b = fit_bins(ref_df[col], categorical=cat)
        binnings[col] = b
        v_all, _ = psi_table(ref_df[col], cur_df[col], b)
        row = {"feature": col, "kind": b["kind"], "n_bins": len(bin_labels(b)),
               "ref_missing_share": float(ref_df[col].isna().mean()),
               "cur_missing_share_2014": float(cur_df[col].isna().mean()), "psi_2014": v_all}
        for q in QUARTERS:
            row[f"psi_{q}"] = psi_table(ref_df[col], cur_df[col].to_numpy()[cur_quarter == q], b)[0]
        row["psi_quarter_max"] = max(row[f"psi_{q}"] for q in QUARTERS)
        row["warn_2014"] = bool(v_all >= WARN)
        row["warn_any_quarter"] = bool(row["psi_quarter_max"] >= WARN)
        row["psi_observed_2014"] = psi_observed(ref_df[col], cur_df[col], b)
        obs_q = [psi_observed(ref_df[col], cur_df[col].to_numpy()[cur_quarter == q], b) for q in QUARTERS]
        row["psi_observed_quarter_max"] = float(np.nanmax(obs_q)) if not np.all(np.isnan(obs_q)) else float("nan")
        row["warn_observed_2014"] = bool(row["psi_observed_2014"] >= WARN)
        rows.append(row)
    out = pd.DataFrame(rows).sort_values("psi_2014", ascending=False, ignore_index=True)
    return out, binnings


def derived_features(X: pd.DataFrame) -> pd.DataFrame:
    """Modelin gördüğü değişkenler (ölçekleme/doldurma öncesi). FeatureDeriver veriden parametre öğrenmez."""
    return FeatureDeriver(extra_cols=tuple(BUREAU_FEATURE_COLS)).fit(X).transform(X).reset_index(drop=True)


# ---------------------------------------------------------------------------
# Şekiller
# ---------------------------------------------------------------------------
def plot_score(sc: pd.DataFrame, bins: pd.DataFrame, path: Path) -> None:
    fig, (ax1, ax2) = plt.subplots(1, 2, figsize=(12, 4.2), gridspec_kw={"width_ratios": [1, 2]})
    x = np.arange(len(sc))
    ax1.bar(x, sc["psi"], color=[C_WARN if w else C_OK for w in sc["warn"]], width=0.6)
    for i, v in enumerate(sc["psi"]):
        ax1.annotate(tr_num(v, 4), (i, v), xytext=(0, 3), textcoords="offset points", ha="center", color=INK2,
                     fontsize=9)
    ax1.axhline(WARN, color=C_WARN, lw=1, ls="--")
    ax1.annotate(f"uyarı {tr_num(WARN, 2)}", (-0.4, WARN), xytext=(0, 3), textcoords="offset points",
                 color=C_WARN, fontsize=8)
    ax1.set_ylim(0, max(WARN * 1.25, sc["psi"].max() * 1.25))
    ax1.set_xticks(x, sc["current"])
    ax1.set_title(f"Skor PSI'ı (referans 2014 {SCORE_REF})")
    ax1.yaxis.set_major_formatter(TR_AXIS)

    last = sc["current"].iloc[-1]
    b = bins[(bins["current"] == last) & (bins["bin"] != MISSING)].reset_index(drop=True)
    xb = np.arange(len(b))
    ax2.bar(xb - 0.2, 100 * b["ref_share"], width=0.4, color=MUTED, label=f"{SCORE_REF} (referans)")
    ax2.bar(xb + 0.2, 100 * b["cur_share"], width=0.4, color="#2a78d6", label=last)
    ax2.set_xticks(xb, [str(i + 1) for i in xb])
    ax2.set_xlabel(f"Skor kutusu ({SCORE_REF}'in 10'luk dilimleri; 1 = en düşük risk)")
    ax2.set_ylabel("Kredi payı (%)")
    ax2.set_title(f"Kutu payları: {SCORE_REF} ve {last}")
    ax2.yaxis.set_major_formatter(TR_AXIS)
    ax2.legend(loc="upper left", fontsize=8)
    fig.tight_layout()
    fig.savefig(path, dpi=150)
    plt.close(fig)


def plot_features(ft: pd.DataFrame, path: Path) -> None:
    ft = ft.sort_values("psi_2014", ascending=True, ignore_index=True)
    fig, (ax1, ax2) = plt.subplots(1, 2, figsize=(13, 0.28 * len(ft) + 1.8), sharey=True)
    y = np.arange(len(ft))
    panels = [(ax1, "psi_2014", "warn_2014", "PSI (eksik kutusu dahil)", "Değişken PSI'ı", True),
              (ax2, "psi_observed_2014", "warn_observed_2014", "PSI (yalnızca gözlenen değerler)",
               "Ek bilgi: eksikler dışarıda", False)]
    for ax, col, wcol, xlabel, title, log in panels:
        ax.barh(y, ft[col], color=[C_WARN if w else C_OK for w in ft[wcol]], height=0.65)
        ax.axvline(WARN, color=C_WARN, lw=1, ls="--", label=f"uyarı sınırı {tr_num(WARN, 2)}")
        for i, v in enumerate(ft[col]):
            if np.isfinite(v):
                ax.annotate(tr_num(v, 3), (v, i), xytext=(4, 0), textcoords="offset points", va="center",
                            color=INK2, fontsize=7.5)
        if log:
            ax.set_xscale("log")
            ax.set_xlim(left=min(1e-3, ft[col].min() / 2), right=ft[col].max() * 4)
        else:
            ax.set_xlim(0, max(WARN * 1.5, ft[col].max() * 1.25))
            ax.xaxis.set_major_formatter(TR_AXIS)
        ax.set_xlabel(f"{xlabel}; 2014 tamamı, referans eğitim 2007–2013")
        ax.set_title(title)
        ax.grid(axis="y", visible=False)
        ax.legend(loc="lower right", fontsize=8)
    ax1.set_yticks(y, ft["feature"], fontsize=8)
    ax1.xaxis.set_major_formatter(plt.FuncFormatter(lambda v, _: f"{v:g}".replace(".", ",")))
    fig.tight_layout()
    fig.savefig(path, dpi=150)
    plt.close(fig)


# ---------------------------------------------------------------------------
# Ana akış
# ---------------------------------------------------------------------------
def main(card_path: Path) -> None:
    for d in (FIG_DIR, TAB_DIR):
        d.mkdir(parents=True, exist_ok=True)
    t0 = time.time()
    model, card, sha = load_model(card_path)

    X_va, _ = load_split("valid")
    q = assign_quarter(X_va[DATE_COL])
    p = model.predict_proba(X_va)[:, 1]
    sc, sc_bins, sc_binning = score_psi(p, q)

    cur = derived_features(X_va)
    del X_va
    X_tr, _ = load_split("train")
    ref = derived_features(X_tr)
    del X_tr
    ft, ft_binnings = feature_psi(ref, cur, q)

    sc.to_csv(OUT_SCORE, index=False, encoding="utf-8")
    sc_bins.to_csv(OUT_SCORE_BINS, index=False, encoding="utf-8")
    ft.to_csv(OUT_FEATURES, index=False, encoding="utf-8")
    plot_score(sc, sc_bins, OUT_FIG_SCORE)
    plot_features(ft, OUT_FIG_FEATURES)

    rep = {
        "task": "T7.2 PSI: skor (referans 2014 Ç1) ve değişkenler (referans eğitim)",
        "git_commit": git_commit(),
        "generated_on": date.today().isoformat(),
        "model": {"version": card["model_version"], "file": card["model_file"], "sha256": sha,
                  "freeze_manifest_sha256": (card.get("frozen") or {}).get("manifest_sha256")},
        "protocol": {
            "formula": "PSI = Σ (g − r) · ln(g / r); paylar en az EPS",
            "eps": EPS, "n_bins": N_BINS, "warn_threshold": WARN,
            "binning": "yalnızca referanstan: ≤ 10 farklı değer → değer başına kutu; aksi hâlde 10'luk dilimler; "
                       "kategorik → referans seviyeleri; görülmemiş değer/seviye ve eksik ayrı kutu",
            "score": {"reference": f"2014 {SCORE_REF}", "current": SCORE_CUR,
                      "score": "dondurulmuş modelin kalibre olasılığı"},
            "features": {"reference": "eğitim 2007–2013", "current": "2014 tamamı ve Ç1–Ç4",
                         "representation": "FeatureDeriver çıktısı + 20 büro alanı; ölçekleme/doldurma öncesi",
                         "categorical": list(CATEGORICAL_COLS)},
        },
        "score_psi": sc.to_dict(orient="records"),
        "score_reference_binning": {"reference": f"2014 {SCORE_REF}", **sc_binning},
        "features_psi": ft.to_dict(orient="records"),
        "features_warn_2014": ft.loc[ft["warn_2014"], "feature"].tolist(),
        "features_warn_any_quarter": ft.loc[ft["warn_any_quarter"], "feature"].tolist(),
        "features_warn_observed_2014": ft.loc[ft["warn_observed_2014"], "feature"].tolist(),
        "feature_reference_binnings": ft_binnings,
        "notes": [
            "Değişken referansı 2007–2013'tür; 2014'e göre birkaç yıllık fark içerdiğinden kaymalar beklenebilir. "
            "Uyarı, modelin bozulduğu anlamına gelmez; T7.1'deki ayırt etme gücüyle birlikte okunmalıdır.",
            "Büro alanlarının eksik payı eğitimin ilk yıllarında yüksektir (2014'te ~%0); bu kayma 'eksik' kutusunda "
            "görünür (ref_missing_share / cur_missing_share_2014). Güncel kümede boş kalan eksik kutusunun payı EPS'ye "
            "yükseltildiği için tek başına ~2,4 PSI üretir; bu değerler eksiklik değişimini gösterir, gözlenen "
            "değerlerin dağılımını değil.",
            "psi_observed_* ek bilgidir: eksik kutusu dışarıda, gözlenen değer payları yeniden ölçeklenerek hesaplanır. "
            "Birincil ölçüt eksik kutusu dahil PSI'dır (psi_2014, psi_Ç1–Ç4).",
            "Skor referans kutu sınırları (score_reference_binning) T9.3'te 2015 skor PSI'ı için aynen kullanılır.",
        ],
        "data": {"test_set_opened": False, "splits_read": ["train", "valid"]},
        "outputs": {"score": f"reports/tables/{OUT_SCORE.name}", "score_bins": f"reports/tables/{OUT_SCORE_BINS.name}",
                    "features": f"reports/tables/{OUT_FEATURES.name}",
                    "figures": [f"reports/figures/{OUT_FIG_SCORE.name}", f"reports/figures/{OUT_FIG_FEATURES.name}"]},
        "seconds": round(time.time() - t0, 1),
    }
    OUT_JSON.write_text(json.dumps(rep, indent=2, ensure_ascii=False), encoding="utf-8")

    print(f"Skor PSI'ı (referans {SCORE_REF}):")
    for _, r in sc.iterrows():
        print(f"  {r['current']}: {r['psi']:.4f}{'  UYARI' if r['warn'] else ''}")
    print(f"Değişken PSI'ı (referans eğitim), 0,10 üstü (2014): {len(rep['features_warn_2014'])} değişken")
    print(f"  yalnızca gözlenen değerlerle 0,10 üstü: {rep['features_warn_observed_2014']}")
    print(ft[["feature", "psi_2014", "psi_quarter_max", "psi_observed_2014", "psi_observed_quarter_max",
              "ref_missing_share", "cur_missing_share_2014"]].to_string(index=False))
    print(f"Yazıldı: {OUT_JSON.relative_to(PROJECT_ROOT)}  ({rep['seconds']} sn)")


if __name__ == "__main__":
    ap = argparse.ArgumentParser(description="KrediLens T7.2 PSI")
    ap.add_argument("--card", type=Path, default=MODEL_CARD_JSON)
    a = ap.parse_args()
    main(a.card)
