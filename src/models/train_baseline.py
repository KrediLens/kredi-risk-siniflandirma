"""KrediLens — T3.2 lojistik regresyon temel çizgisi.

Yöntem (Hafta 3 raporu, Bölüm 2.2–2.3): T3.1 ön işleme hattı (ölçekli) + sınıf ağırlıklı lojistik regresyon
(L2, C=1, lbfgs, en çok 2.000 yineleme). Ayar araması yapılmaz; temel çizgi karşılaştırma noktasıdır.
Eğitim 2007–2013'te; ölçütler eğitim (aşırı uyum kontrolü) ve doğrulama (2014) kümesinde. Test açılmaz.

Kurum notunun sıralı puan olarak ölçülmesi bu betiğin işi değildir (Dila).

Kullanım:
    python -m src.models.train_baseline [--n-boot 1000]
"""
from __future__ import annotations

import argparse
import json
import subprocess
import warnings
from pathlib import Path

import joblib
import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np
import pandas as pd
import sklearn
from sklearn.exceptions import ConvergenceWarning
from sklearn.linear_model import LogisticRegression
from sklearn.pipeline import Pipeline

from src.data.leakage import assert_no_leakage, is_leaky
from src.evaluation.metrics import bootstrap_ci, evaluate, ks_points, ks_statistic, roc_auc, roc_points
from src.models.preprocessing import (
    DEFAULT_MIN_FREQUENCY, PROJECT_ROOT, SPLIT_PATHS, FeatureDeriver, build_preprocessor, load_split,
)

RANDOM_STATE = 42
LR_PARAMS = dict(penalty="l2", C=1.0, solver="lbfgs", max_iter=2000,
                 class_weight="balanced", random_state=RANDOM_STATE)

REPORTS = PROJECT_ROOT / "reports"
FIG_DIR, TAB_DIR = REPORTS / "figures", REPORTS / "tables"
MODEL_PATH = PROJECT_ROOT / "models" / "artifacts" / "baseline_logreg.joblib"

# --- Şekil stili (T2.4 ile aynı; T7.5'te tek modülde birleştirilecek) ----------------------------
SURFACE, INK, INK2, MUTED, GRID, AXIS = "#fcfcfb", "#0b0b0b", "#52514e", "#898781", "#e1e0d9", "#c3c2b7"
BLUE, ORANGE, RED = "#2a78d6", "#eb6834", "#e34948"
plt.rcParams.update({
    "figure.facecolor": SURFACE, "axes.facecolor": SURFACE, "savefig.facecolor": SURFACE,
    "font.family": ["Segoe UI", "DejaVu Sans", "sans-serif"], "font.size": 10,
    "text.color": INK, "axes.labelcolor": INK2, "axes.titlecolor": INK,
    "axes.titlesize": 12, "axes.titleweight": "bold", "axes.titlelocation": "left",
    "axes.edgecolor": AXIS, "axes.spines.top": False, "axes.spines.right": False,
    "axes.grid": True, "grid.color": GRID, "grid.linewidth": 0.8, "axes.axisbelow": True,
    "xtick.color": MUTED, "ytick.color": MUTED, "xtick.labelcolor": INK2, "ytick.labelcolor": INK2,
    "legend.frameon": False,
})


def tr_num(v: float, nd: int = 3) -> str:
    return f"{v:.{nd}f}".replace(".", ",")


TR_AXIS = plt.FuncFormatter(lambda v, _: f"{v:g}".replace(".", ","))   # eksenlerde Türkçe ondalık


def git_commit() -> str | None:
    try:
        return subprocess.run(["git", "rev-parse", "HEAD"], cwd=PROJECT_ROOT, capture_output=True,
                              text=True, check=True).stdout.strip()
    except Exception:
        return None


# ---------------------------------------------------------------------------
# Şekiller
# ---------------------------------------------------------------------------
def plot_roc(curves: dict, path: Path) -> None:
    fig, ax = plt.subplots(figsize=(6, 6))
    ax.plot([0, 1], [0, 1], color=MUTED, ls="--", lw=1)
    for (label, color), (roc, auc) in zip([("Eğitim (2007–2013)", BLUE), ("Doğrulama (2014)", ORANGE)],
                                          curves.values()):
        ax.plot(roc["fpr"], roc["tpr"], color=color, lw=2, label=f"{label} — ROC-AUC {tr_num(auc)}")
    ax.set_xlim(0, 1); ax.set_ylim(0, 1); ax.set_aspect("equal")
    ax.xaxis.set_major_formatter(TR_AXIS); ax.yaxis.set_major_formatter(TR_AXIS)
    ax.set_xlabel("Yanlış pozitif oranı (ödenen kredilerde)")
    ax.set_ylabel("Doğru pozitif oranı (batık kredilerde)")
    ax.set_title("Lojistik regresyon — ROC eğrisi")
    ax.legend(loc="lower right")
    fig.savefig(path, dpi=150, bbox_inches="tight"); plt.close(fig)


def plot_ks(ks_df: pd.DataFrame, ks: float, path: Path) -> None:
    diff = (ks_df["cdf_good"] - ks_df["cdf_bad"]).abs()
    i = int(diff.idxmax()); r = ks_df.loc[i]
    fig, ax = plt.subplots(figsize=(8, 5))
    ax.plot(ks_df["score"], ks_df["cdf_good"], color=BLUE, lw=2, label="Ödenen krediler (y=0)")
    ax.plot(ks_df["score"], ks_df["cdf_bad"], color=ORANGE, lw=2, label="Batık krediler (y=1)")
    ax.vlines(r["score"], r["cdf_bad"], r["cdf_good"], color=INK2, lw=1.5)
    # Not, eğrilerin altındaki boş alana yazılır ve KS çizgisine okla bağlanır
    ax.annotate(f"KS = {tr_num(ks)}\nskor ≈ {tr_num(r['score'], 2)}", (r["score"], r["cdf_bad"]),
                xytext=(r["score"] + 0.12, 0.15), textcoords="data", va="center", color=INK2, fontsize=9,
                arrowprops=dict(arrowstyle="-", color=MUTED, lw=1))
    ax.yaxis.set_major_formatter(plt.FuncFormatter(lambda v, _: "%" + f"{v * 100:.0f}"))
    ax.xaxis.set_major_formatter(TR_AXIS)
    ax.set_xlabel("Model skoru (sınıf ağırlıklı olasılık; kalibre değil)")
    ax.set_ylabel("Kümülatif pay")
    ax.set_title("Lojistik regresyon — KS eğrisi (doğrulama 2014)")
    ax.legend(loc="lower right")
    fig.savefig(path, dpi=150, bbox_inches="tight"); plt.close(fig)


def plot_coefs(coefs: pd.DataFrame, path: Path) -> None:
    c = coefs.sort_values("coef")
    fig, ax = plt.subplots(figsize=(9, 0.28 * len(c) + 1.2))
    colors = [RED if v > 0 else BLUE for v in c["coef"]]
    ax.barh(c["feature"], c["coef"], color=colors, height=0.7)
    for y, v in enumerate(c["coef"]):
        ax.text(v, y, f" {tr_num(v)} " if v >= 0 else f" {tr_num(v)} ", va="center",
                ha="left" if v >= 0 else "right", fontsize=8, color=INK2)
    ax.axvline(0, color=AXIS, lw=1)
    ax.grid(axis="y", visible=False)
    lim = c["coef"].abs().max() * 1.3
    ax.set_xlim(-lim, lim)
    ax.xaxis.set_major_formatter(TR_AXIS)
    ax.set_xlabel("Standartlaştırılmış katsayı (+ riski artırır, − azaltır)")
    ax.set_title("Lojistik regresyon — katsayılar")
    fig.savefig(path, dpi=150, bbox_inches="tight"); plt.close(fig)


# ---------------------------------------------------------------------------
# Ana akış
# ---------------------------------------------------------------------------
def main(n_boot: int) -> None:
    for d in (FIG_DIR, TAB_DIR, MODEL_PATH.parent):
        d.mkdir(parents=True, exist_ok=True)

    X_tr, y_tr = load_split("train")
    X_va, y_va = load_split("valid")

    # Eğitimden önce sızıntı denetimi (CLAUDE.md Bölüm 2): model girdisine dönüşen sütunlar
    assert_no_leakage(FeatureDeriver().fit(X_tr.head(100)).transform(X_tr.head(100)).columns)

    model = Pipeline([
        ("pre", build_preprocessor(scale=True, min_frequency=DEFAULT_MIN_FREQUENCY)),
        ("clf", LogisticRegression(**LR_PARAMS)),
    ])
    with warnings.catch_warnings(record=True) as caught:
        warnings.simplefilter("always", ConvergenceWarning)
        model.fit(X_tr, y_tr)
    converged = not any(issubclass(w.category, ConvergenceWarning) for w in caught)

    features = [str(f) for f in model.named_steps["pre"].get_feature_names_out()]
    assert not [f for f in features if is_leaky(f)]

    p_tr = model.predict_proba(X_tr)[:, 1]
    p_va = model.predict_proba(X_va)[:, 1]
    m_tr, m_va = evaluate(y_tr, p_tr), evaluate(y_va, p_va)
    ci_va = bootstrap_ci(y_va, p_va, {"roc_auc": roc_auc, "ks": ks_statistic},
                         n_boot=n_boot, random_state=RANDOM_STATE)

    clf = model.named_steps["clf"]
    coefs = pd.DataFrame({"feature": features, "coef": clf.coef_[0]})
    coefs["abs_coef"] = coefs["coef"].abs()
    coefs["odds_ratio"] = np.exp(coefs["coef"])
    coefs = coefs.sort_values("abs_coef", ascending=False).reset_index(drop=True)
    coefs.to_csv(TAB_DIR / "baseline_coefficients.csv", index=False, encoding="utf-8")

    plot_roc({"train": (roc_points(y_tr, p_tr), m_tr["roc_auc"]),
              "valid": (roc_points(y_va, p_va), m_va["roc_auc"])}, FIG_DIR / "roc_baseline.png")
    plot_ks(ks_points(y_va, p_va), m_va["ks"], FIG_DIR / "ks_baseline.png")
    plot_coefs(coefs, FIG_DIR / "coef_baseline.png")

    joblib.dump(model, MODEL_PATH)

    report = {
        "task": "T3.2 lojistik regresyon temel çizgisi",
        "git_commit": git_commit(), "sklearn_version": sklearn.__version__,
        "data": {"train": str(SPLIT_PATHS["train"]), "valid": str(SPLIT_PATHS["valid"]),
                 "n_train": len(y_tr), "n_valid": len(y_va), "test_set_opened": False},
        "model": {"type": "LogisticRegression", "params": LR_PARAMS, "n_features": len(features),
                  "intercept": float(clf.intercept_[0]), "n_iter": int(clf.n_iter_[0]),
                  "converged": converged, "preprocessing_min_frequency": DEFAULT_MIN_FREQUENCY},
        "metrics": {"train": m_tr, "valid": m_va},
        "valid_bootstrap_ci": ci_va,
        "train_minus_valid_auc": m_tr["roc_auc"] - m_va["roc_auc"],
        "notes": [
            "class_weight='balanced' olasılıkları gerçek batık oranının üstüne kaydırır; Brier/ECE/log kayıp "
            "bu nedenle kötüdür ve kalibrasyon T4.3'te yapılır. ROC-AUC ve KS sıralamaya dayandığı için etkilenmez.",
            "Kategorik değişkenler tam one-hot kodlanmıştır (seviye düşürülmez); L2 düzenlileştirme katsayıları "
            "belirli kılar, kategori katsayıları birbirine göre yorumlanmalıdır.",
            "purpose_educational 2014'te hiç görülmez; doğrulamada bu sütun sıfırdır.",
        ],
        "outputs": {
            "model": str(MODEL_PATH.relative_to(PROJECT_ROOT)),
            "coefficients": "reports/tables/baseline_coefficients.csv",
            "figures": ["reports/figures/roc_baseline.png", "reports/figures/ks_baseline.png",
                        "reports/figures/coef_baseline.png"],
        },
    }
    (REPORTS / "baseline_metrics.json").write_text(json.dumps(report, indent=2, ensure_ascii=False),
                                                   encoding="utf-8")

    print(f"Yakınsadı: {converged} (yineleme {clf.n_iter_[0]})")
    for name, m in [("Eğitim", m_tr), ("Doğrulama", m_va)]:
        print(f"{name:10s} ROC-AUC {m['roc_auc']:.4f}  Gini {m['gini']:.4f}  KS {m['ks']:.4f}  "
              f"Brier {m['brier']:.4f}  ECE {m['ece']:.4f}  LogLoss {m['log_loss']:.4f}")
    for k, v in ci_va.items():
        print(f"Doğrulama {k} %95 aralık: [{v['ci_low']:.4f}, {v['ci_high']:.4f}] (n_boot={v['n_boot']})")


if __name__ == "__main__":
    ap = argparse.ArgumentParser(description="KrediLens T3.2 lojistik regresyon temel çizgisi")
    ap.add_argument("--n-boot", type=int, default=1000, help="Doğrulama güven aralığı için yeniden örnekleme sayısı")
    main(ap.parse_args().n_boot)
