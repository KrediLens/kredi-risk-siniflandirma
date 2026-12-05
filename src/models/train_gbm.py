"""KrediLens — T4.1 XGBoost ve LightGBM (ana model adayları).

Yöntem (Hafta 4 raporu, Bölüm 2.1–2.2; CLAUDE.md T4.1):
  - T3.1 ön işleme hattı (scale=False), yalnızca eğitimde fit.
  - Ağaç sayısı erken durdurmayla doğrulamanın A parçasında (Ocak–Haziran 2014) ROC-AUC'ye göre seçilir.
    B parçası (Temmuz–Aralık 2014) hiçbir seçimde kullanılmaz; asıl karşılaştırma B'dedir.
  - Sabit, elle seçilmiş orta değerli parametreler; ayar araması T4.2'dedir.
  - Her model sınıf ağırlıklı (scale_pos_weight = eğitimdeki ödenen/batık oranı) ve ağırlıksız eğitilir.
  - LR temel çizgisi (T3.2) ile B'de eşli yeniden örneklemeli karşılaştırma.
Test kümesi açılmaz.

Kullanım:
    python -m src.models.train_gbm [--n-boot 1000] [--n-jobs 4]
"""
from __future__ import annotations

import argparse
import json
import subprocess
import time
from pathlib import Path

import joblib
import lightgbm as lgb
import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np
import pandas as pd
import sklearn
import xgboost as xgb
from sklearn.pipeline import Pipeline

from src.data.leakage import assert_no_leakage, is_leaky
from src.evaluation.metrics import (
    bootstrap_ci, evaluate, ks_statistic, paired_bootstrap_diff, roc_auc, roc_points,
)
from src.models.preprocessing import (
    DEFAULT_MIN_FREQUENCY, PROJECT_ROOT, FeatureDeriver, build_preprocessor, load_split, split_valid_ab,
)

RANDOM_STATE = 42
MAX_TREES = 2000
EARLY_STOPPING_ROUNDS = 100

XGB_PARAMS = dict(learning_rate=0.05, max_depth=5, min_child_weight=10, subsample=0.8,
                  colsample_bytree=0.8, reg_lambda=1.0, tree_method="hist")
LGBM_PARAMS = dict(learning_rate=0.05, num_leaves=31, min_child_samples=100, subsample=0.8,
                   subsample_freq=1, colsample_bytree=0.8, reg_lambda=1.0)

REPORTS = PROJECT_ROOT / "reports"
FIG_DIR, TAB_DIR = REPORTS / "figures", REPORTS / "tables"
ART_DIR = PROJECT_ROOT / "models" / "artifacts"
BASELINE_PATH = ART_DIR / "baseline_logreg.joblib"

# --- Şekil stili (T2.4/T3.2 ile aynı; T7.5'te tek modülde birleştirilecek) ------------------------
SURFACE, INK, INK2, MUTED, GRID, AXIS = "#fcfcfb", "#0b0b0b", "#52514e", "#898781", "#e1e0d9", "#c3c2b7"
SERIES = {"lr": "#2a78d6", "xgb": "#eb6834", "lgbm": "#1baf7a"}   # kategorik paletin ilk üç yuvası
LABELS = {"lr": "Lojistik regresyon", "xgb": "XGBoost", "lgbm": "LightGBM"}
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
TR_AXIS = plt.FuncFormatter(lambda v, _: f"{v:g}".replace(".", ","))


def tr_num(v: float, nd: int = 3) -> str:
    return f"{v:.{nd}f}".replace(".", ",")


def git_commit() -> str | None:
    try:
        return subprocess.run(["git", "rev-parse", "HEAD"], cwd=PROJECT_ROOT, capture_output=True,
                              text=True, check=True).stdout.strip()
    except Exception:
        return None


# ---------------------------------------------------------------------------
# Eğitim
# ---------------------------------------------------------------------------
def fit_xgb(Z_tr, y_tr, Z_a, y_a, spw: float, n_jobs: int, params: dict | None = None,
            max_trees: int = MAX_TREES):
    """params/max_trees verilmezse T4.1'in sabit parametreleri ve 2000 ağaç (T4.2 araması için açık)."""
    clf = xgb.XGBClassifier(n_estimators=max_trees, early_stopping_rounds=EARLY_STOPPING_ROUNDS,
                            eval_metric="auc", scale_pos_weight=spw, n_jobs=n_jobs,
                            random_state=RANDOM_STATE, **(XGB_PARAMS if params is None else params))
    clf.fit(Z_tr, y_tr, eval_set=[(Z_a, y_a)], verbose=False)
    n_trees = int(clf.best_iteration) + 1
    gain = clf.get_booster().get_score(importance_type="total_gain")
    return clf, n_trees, gain


def fit_lgbm(Z_tr, y_tr, Z_a, y_a, spw: float, n_jobs: int, params: dict | None = None,
             max_trees: int = MAX_TREES):
    """params/max_trees verilmezse T4.1'in sabit parametreleri ve 2000 ağaç (T4.2 araması için açık)."""
    clf = lgb.LGBMClassifier(n_estimators=max_trees, metric="auc", scale_pos_weight=spw, n_jobs=n_jobs,
                             random_state=RANDOM_STATE, verbose=-1,
                             **(LGBM_PARAMS if params is None else params))
    clf.fit(Z_tr, y_tr, eval_X=(Z_a,), eval_y=(y_a,),
            callbacks=[lgb.early_stopping(EARLY_STOPPING_ROUNDS, verbose=False)])
    n_trees = int(clf.best_iteration_)
    b = clf.booster_
    gain = dict(zip(b.feature_name(), b.feature_importance(importance_type="gain")))
    return clf, n_trees, gain


# ---------------------------------------------------------------------------
# Şekiller
# ---------------------------------------------------------------------------
def plot_roc(curves: dict, path: Path) -> None:
    fig, ax = plt.subplots(figsize=(6.2, 6.2))
    ax.plot([0, 1], [0, 1], color=MUTED, ls="--", lw=1)
    for key, (roc, auc) in curves.items():
        ax.plot(roc["fpr"], roc["tpr"], color=SERIES[key], lw=2, label=f"{LABELS[key]} — ROC-AUC {tr_num(auc)}")
    ax.set_xlim(0, 1); ax.set_ylim(0, 1); ax.set_aspect("equal")
    ax.xaxis.set_major_formatter(TR_AXIS); ax.yaxis.set_major_formatter(TR_AXIS)
    ax.set_xlabel("Yanlış pozitif oranı (ödenen kredilerde)")
    ax.set_ylabel("Doğru pozitif oranı (batık kredilerde)")
    ax.set_title("ROC karşılaştırması — doğrulama B (Tem–Ara 2014)")
    ax.legend(loc="lower right", title="Ağaç modelleri ağırlıksız", title_fontsize=8)
    fig.savefig(path, dpi=150, bbox_inches="tight"); plt.close(fig)


def plot_importance(imp: pd.DataFrame, path: Path, top: int = 20) -> None:
    fig, axes = plt.subplots(1, 2, figsize=(13, 0.32 * top + 1.5))
    for ax, key in zip(axes, ["xgb", "lgbm"]):
        d = imp[imp["model"] == f"{key}_unweighted"].nlargest(top, "gain_share").iloc[::-1]
        ax.barh(d["feature"], d["gain_share"], color=SERIES[key], height=0.7)
        for y, v in enumerate(d["gain_share"]):
            ax.text(v, y, " %" + tr_num(v * 100, 1), va="center", fontsize=8, color=INK2)
        ax.grid(axis="y", visible=False)
        ax.xaxis.set_major_formatter(plt.FuncFormatter(lambda v, _: "%" + f"{v * 100:g}".replace(".", ",")))
        ax.set_xlim(0, d["gain_share"].max() * 1.25)
        ax.set_title(f"{LABELS[key]} (ağırlıksız)")
        ax.set_xlabel("Toplam kazanç payı")
    fig.suptitle(f"Özellik önemi — ilk {top} özellik", x=0.01, ha="left", fontweight="bold")
    fig.tight_layout()
    fig.savefig(path, dpi=150, bbox_inches="tight"); plt.close(fig)


# ---------------------------------------------------------------------------
# Ana akış
# ---------------------------------------------------------------------------
def main(n_boot: int, n_jobs: int) -> None:
    for d in (FIG_DIR, TAB_DIR, ART_DIR):
        d.mkdir(parents=True, exist_ok=True)
    if not BASELINE_PATH.exists():
        raise FileNotFoundError(f"{BASELINE_PATH} yok; önce `python -m src.models.train_baseline` çalıştırın.")

    X_tr, y_tr = load_split("train")
    X_va, y_va = load_split("valid")
    X_a, y_a, X_b, y_b = split_valid_ab(X_va, y_va)
    sets = {"train": (X_tr, y_tr), "valid": (X_va, y_va), "valid_A": (X_a, y_a), "valid_B": (X_b, y_b)}

    # Eğitimden önce sızıntı denetimi
    assert_no_leakage(FeatureDeriver().fit(X_tr.head(100)).transform(X_tr.head(100)).columns)

    pre = build_preprocessor(scale=False, min_frequency=DEFAULT_MIN_FREQUENCY)
    Z_tr = pre.fit_transform(X_tr)                 # parametreler yalnızca eğitimden
    Z_a = pre.transform(X_a)
    assert not [c for c in Z_tr.columns if is_leaky(c)]

    spw_ratio = float((y_tr == 0).sum() / (y_tr == 1).sum())   # ödenen / batık (eğitim)

    # --- LR temel çizgisi (T3.2 modeli) -------------------------------------
    lr = joblib.load(BASELINE_PATH)
    preds = {"lr": {k: lr.predict_proba(X)[:, 1] for k, (X, _) in sets.items()}}
    info = {"lr": {"model": "lr", "weighting": "balanced", "n_trees": None, "fit_seconds": None}}

    # --- Ağaç modelleri ------------------------------------------------------
    importances = []
    for model_key, fit_fn, params in [("xgb", fit_xgb, XGB_PARAMS), ("lgbm", fit_lgbm, LGBM_PARAMS)]:
        for weighting, spw in [("unweighted", 1.0), ("weighted", spw_ratio)]:
            name = f"{model_key}_{weighting}"
            t0 = time.perf_counter()
            clf, n_trees, gain = fit_fn(Z_tr, y_tr, Z_a, y_a, spw, n_jobs)
            secs = time.perf_counter() - t0
            pipe = Pipeline([("pre", pre), ("clf", clf)])   # fit edilmiş adımlar; tek dosya
            joblib.dump(pipe, ART_DIR / f"{name}.joblib")
            preds[name] = {k: pipe.predict_proba(X)[:, 1] for k, (X, _) in sets.items()}
            info[name] = {"model": model_key, "weighting": weighting, "scale_pos_weight": spw,
                          "n_trees": n_trees, "hit_max_trees": n_trees >= MAX_TREES,
                          "fit_seconds": round(secs, 1), "params": params}
            total = sum(gain.values())
            importances += [{"model": name, "feature": f, "gain": g, "gain_share": g / total}
                            for f, g in gain.items()]
            print(f"{name:18s} ağaç {n_trees:4d}  süre {secs:5.1f} sn  "
                  f"B ROC-AUC {roc_auc(y_b, preds[name]['valid_B']):.4f}")

    # --- Ölçütler ------------------------------------------------------------
    rows, metrics = [], {}
    for name, p in preds.items():
        metrics[name] = {k: evaluate(sets[k][1], p[k]) for k in sets}
        for k, m in metrics[name].items():
            rows.append({"model": name, "weighting": info[name]["weighting"], "n_trees": info[name]["n_trees"],
                         "set": k, **{c: m[c] for c in ["n", "positive_rate", "mean_pred", "roc_auc", "gini",
                                                        "ks", "brier", "log_loss", "ece"]}})
    comp = pd.DataFrame(rows)
    comp["mean_pred_over_observed"] = comp["mean_pred"] / comp["positive_rate"]
    comp.to_csv(TAB_DIR / "model_comparison.csv", index=False, encoding="utf-8")

    imp = pd.DataFrame(importances).sort_values(["model", "gain_share"], ascending=[True, False])
    imp.to_csv(TAB_DIR / "gbm_feature_importance.csv", index=False, encoding="utf-8")

    # --- B'de aralıklar ve LR ile eşli fark ------------------------------------
    two = {"roc_auc": roc_auc, "ks": ks_statistic}
    ci_b, diff_vs_lr = {}, {}
    for name, p in preds.items():
        ci_b[name] = bootstrap_ci(y_b, p["valid_B"], two, n_boot=n_boot, random_state=RANDOM_STATE)
        if name != "lr":
            diff_vs_lr[name] = paired_bootstrap_diff(y_b, p["valid_B"], preds["lr"]["valid_B"], two,
                                                     n_boot=n_boot, random_state=RANDOM_STATE)

    candidate = max((n for n in preds if n != "lr"), key=lambda n: metrics[n]["valid_B"]["roc_auc"])

    # --- Şekiller ------------------------------------------------------------
    plot_roc({k: (roc_points(y_b, preds[n]["valid_B"]), metrics[n]["valid_B"]["roc_auc"])
              for k, n in [("lr", "lr"), ("xgb", "xgb_unweighted"), ("lgbm", "lgbm_unweighted")]},
             FIG_DIR / "roc_compare.png")
    plot_importance(imp, FIG_DIR / "importance_gbm.png")

    report = {
        "task": "T4.1 XGBoost ve LightGBM",
        "git_commit": git_commit(),
        "versions": {"sklearn": sklearn.__version__, "xgboost": xgb.__version__, "lightgbm": lgb.__version__},
        "data": {"n_train": len(y_tr), "n_valid": len(y_va), "n_valid_A": len(y_a), "n_valid_B": len(y_b),
                 "valid_A": "Ocak–Haziran 2014 (erken durdurma)", "valid_B": "Temmuz–Aralık 2014 (değerlendirme)",
                 "test_set_opened": False},
        "setup": {"max_trees": MAX_TREES, "early_stopping_rounds": EARLY_STOPPING_ROUNDS,
                  "early_stopping_metric": "roc_auc", "early_stopping_set": "valid_A", "n_jobs": n_jobs,
                  "random_state": RANDOM_STATE, "scale_pos_weight_ratio_train": spw_ratio,
                  "preprocessing": {"scale": False, "min_frequency": DEFAULT_MIN_FREQUENCY}},
        "models": info,
        "metrics": metrics,
        "valid_B_bootstrap_ci": ci_b,
        "valid_B_paired_diff_vs_lr": diff_vs_lr,
        "main_model_candidate": {"name": candidate, "criterion": "doğrulama B ROC-AUC (en yüksek)",
                                 "note": "Kesin seçim T4.2 (arama) ve T4.3 (kalibrasyon) sonrasında yapılır."},
        "notes": [
            "Doğrulamanın tamamı ve A parçasındaki ölçütler, ağaç sayısı A'da seçildiği için hafif iyimserdir; "
            "karşılaştırma B parçasında yapılmalıdır.",
            "scale_pos_weight olasılıkları gerçek batık oranının üstüne kaydırır; etkisi mean_pred_over_observed, "
            "Brier ve ECE sütunlarında görülür.",
        ],
        "outputs": {"comparison": "reports/tables/model_comparison.csv",
                    "importance": "reports/tables/gbm_feature_importance.csv",
                    "figures": ["reports/figures/roc_compare.png", "reports/figures/importance_gbm.png"],
                    "models": [f"models/artifacts/{n}.joblib" for n in preds if n != "lr"]},
    }
    (REPORTS / "gbm_metrics.json").write_text(json.dumps(report, indent=2, ensure_ascii=False), encoding="utf-8")

    b = comp[comp["set"] == "valid_B"].set_index("model")
    print("\nDoğrulama B (Tem–Ara 2014):")
    print(b[["n_trees", "roc_auc", "ks", "brier", "ece", "mean_pred_over_observed"]].round(4).to_string())
    for n, d in diff_vs_lr.items():
        r = d["roc_auc"]
        print(f"{n:18s} ROC-AUC farkı (LR'ye göre) {r['diff']:+.4f}  %95 [{r['ci_low']:+.4f}, {r['ci_high']:+.4f}]")
    print(f"Ana model adayı: {candidate}")


if __name__ == "__main__":
    ap = argparse.ArgumentParser(description="KrediLens T4.1 XGBoost ve LightGBM")
    ap.add_argument("--n-boot", type=int, default=1000)
    ap.add_argument("--n-jobs", type=int, default=4)
    a = ap.parse_args()
    main(a.n_boot, a.n_jobs)
