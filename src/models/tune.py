"""KrediLens — T4.2 Optuna hiperparametre araması (XGBoost ve LightGBM).

Yöntem (Hafta 4 raporu, Bölüm 2.2; CLAUDE.md T4.2):
  - Örnekleyici TPE (seed=42); amaç doğrulama ROC-AUC'si.
  - Erken durdurma VE amaç değeri doğrulamanın A parçasında (Ocak–Haziran 2014) hesaplanır.
    B parçası (Temmuz–Aralık 2014) bu betikte hiç dönüştürülmez ve hiçbir seçime girmez; ayarlı modelin
    T4.1 modeliyle karşılaştırması ve kalibrasyon değerlendirmesi B'de yapılır (T5.1, T4.3).
  - Ön işleme hattı (T3.1, scale=False) yalnızca eğitimde ve bir kez fit edilir.
  - Denemeler sıralı çalışır (study n_jobs=1); çekirdek sayısı model içinde verilir (ısınmaya karşı).
  - Bu betik yeniden eğitim yapmaz ve model dosyası yazmaz; en iyi parametrelerle yeniden eğitim T5.1'dedir.
Test kümesi açılmaz.

Kullanım:
    python -m src.models.tune [--model both] [--n-trials 10] [--n-jobs 4] [--max-trees 1500]
                              [--timeout SANİYE] [--out reports/tuning]
"""
from __future__ import annotations

import argparse
import json
import time
from pathlib import Path

import lightgbm as lgb
import matplotlib.pyplot as plt
import numpy as np
import optuna
import pandas as pd
import sklearn
import xgboost as xgb

from src.data.leakage import assert_no_leakage, is_leaky
from src.evaluation.metrics import roc_auc
from src.models.preprocessing import (
    DEFAULT_MIN_FREQUENCY, PROJECT_ROOT, FeatureDeriver, build_preprocessor, load_split, split_valid_ab,
)
from src.models.train_gbm import (   # train_gbm içe aktarılınca ortak şekil stili de yüklenir
    EARLY_STOPPING_ROUNDS, INK2, LABELS, MUTED, RANDOM_STATE, SERIES, TR_AXIS, fit_lgbm, fit_xgb,
    git_commit, tr_num,
)

DEFAULT_OUT = PROJECT_ROOT / "reports" / "tuning"
DEFAULT_N_TRIALS = 10
DEFAULT_MAX_TREES = 1500
FIT_FNS = {"xgb": fit_xgb, "lgbm": fit_lgbm}

# Arama uzayı (Hafta 4 raporu Bölüm 2.2'deki yöntem). Biçim: ad -> (tür, alt, üst, log).
# scale_pos_weight ayrıca seçilir: {1, eğitimdeki ödenen/batık oranı}; oran veriden hesaplanır.
COMMON_SPACE = {
    "learning_rate": ("float", 0.01, 0.2, True),
    "subsample": ("float", 0.5, 1.0, False),
    "colsample_bytree": ("float", 0.5, 1.0, False),
    "reg_lambda": ("float", 0.01, 10.0, True),
    "reg_alpha": ("float", 0.001, 10.0, True),
}
SEARCH_SPACE = {
    "xgb": {**COMMON_SPACE,
            "max_depth": ("int", 2, 8, False),
            "min_child_weight": ("float", 1.0, 100.0, True),
            "gamma": ("float", 0.0, 5.0, False)},
    "lgbm": {**COMMON_SPACE,
             "num_leaves": ("int", 8, 128, True),
             "min_child_samples": ("int", 20, 500, True)},
}
FIXED_PARAMS = {"xgb": {"tree_method": "hist"}, "lgbm": {"subsample_freq": 1}}


# ---------------------------------------------------------------------------
# Arama uzayı ve amaç fonksiyonu
# ---------------------------------------------------------------------------
def suggest_params(trial: optuna.trial.BaseTrial, model: str, spw_ratio: float) -> tuple[dict, float]:
    """Denemenin model parametrelerini ve scale_pos_weight değerini döndürür."""
    params = {}
    for name, (kind, low, high, log) in SEARCH_SPACE[model].items():
        if kind == "int":
            params[name] = trial.suggest_int(name, low, high, log=log)
        else:
            params[name] = trial.suggest_float(name, low, high, log=log)
    weighting = trial.suggest_categorical("weighting", ["unweighted", "weighted"])
    spw = 1.0 if weighting == "unweighted" else spw_ratio
    return {**params, **FIXED_PARAMS[model]}, spw


def make_objective(model: str, Z_tr, y_tr, Z_a, y_a, spw_ratio: float, n_jobs: int, max_trees: int):
    fit_fn = FIT_FNS[model]

    def objective(trial: optuna.trial.Trial) -> float:
        params, spw = suggest_params(trial, model, spw_ratio)
        t0 = time.perf_counter()
        clf, n_trees, _ = fit_fn(Z_tr, y_tr, Z_a, y_a, spw, n_jobs, params=params, max_trees=max_trees)
        auc_a = roc_auc(y_a, clf.predict_proba(Z_a)[:, 1])   # en iyi turdaki model (erken durdurma)
        trial.set_user_attr("n_trees", int(n_trees))
        trial.set_user_attr("hit_max_trees", bool(n_trees >= max_trees))
        trial.set_user_attr("scale_pos_weight", float(spw))
        trial.set_user_attr("fit_seconds", round(time.perf_counter() - t0, 2))
        return auc_a

    return objective


def run_study(model: str, objective, n_trials: int, timeout: float | None) -> optuna.Study:
    study = optuna.create_study(direction="maximize", study_name=f"kredilens_{model}",
                                sampler=optuna.samplers.TPESampler(seed=RANDOM_STATE))
    study.optimize(objective, n_trials=n_trials, timeout=timeout, n_jobs=1, gc_after_trial=True)
    return study


# ---------------------------------------------------------------------------
# Günlük ve şekiller
# ---------------------------------------------------------------------------
def trials_table(study: optuna.Study, model: str) -> pd.DataFrame:
    rows = []
    for t in study.trials:
        rows.append({
            "model": model, "trial": t.number, "state": t.state.name,
            "valid_A_roc_auc": t.value,
            "n_trees": t.user_attrs.get("n_trees"), "hit_max_trees": t.user_attrs.get("hit_max_trees"),
            "fit_seconds": t.user_attrs.get("fit_seconds"),
            "weighting": t.params.get("weighting"), "scale_pos_weight": t.user_attrs.get("scale_pos_weight"),
            **{k: t.params.get(k) for k in SEARCH_SPACE[model]},
        })
    return pd.DataFrame(rows)


def best_record(study: optuna.Study, model: str) -> dict:
    b = study.best_trial
    params = {k: b.params[k] for k in SEARCH_SPACE[model]}
    return {
        "model": model, "best_trial": b.number, "valid_A_roc_auc": b.value,
        "weighting": b.params["weighting"], "scale_pos_weight": b.user_attrs["scale_pos_weight"],
        "n_trees": b.user_attrs["n_trees"], "hit_max_trees": b.user_attrs["hit_max_trees"],
        "params": {**params, **FIXED_PARAMS[model]},
        "n_trials_complete": sum(t.state == optuna.trial.TrialState.COMPLETE for t in study.trials),
    }


def plot_history(tab: pd.DataFrame, model: str, path: Path) -> None:
    d = tab[tab["state"] == "COMPLETE"]
    fig, ax = plt.subplots(figsize=(7, 4))
    ax.scatter(d["trial"], d["valid_A_roc_auc"], color=SERIES[model], s=28, label="Deneme", zorder=3)
    ax.step(d["trial"], d["valid_A_roc_auc"].cummax(), where="post", color=INK2, lw=1.5,
            label="O ana kadarki en iyi")
    best = d.loc[d["valid_A_roc_auc"].idxmax()]
    ax.annotate(f" en iyi {tr_num(best['valid_A_roc_auc'], 4)}", (best["trial"], best["valid_A_roc_auc"]),
                fontsize=8, color=INK2, va="bottom")
    ax.margins(x=0.12, y=0.15)
    ax.yaxis.set_major_formatter(TR_AXIS)
    ax.xaxis.set_major_locator(plt.MaxNLocator(integer=True))
    ax.set_xlabel("Deneme numarası")
    ax.set_ylabel("ROC-AUC (doğrulama A, Oca–Haz 2014)")
    ax.set_title(f"Optuna araması — {LABELS[model]}")
    ax.legend(loc="upper left", bbox_to_anchor=(1.01, 1), labelcolor=MUTED)
    fig.savefig(path, dpi=150, bbox_inches="tight"); plt.close(fig)


def space_for_report() -> dict:
    out = {}
    for m, space in SEARCH_SPACE.items():
        out[m] = {k: {"type": kind, "low": lo, "high": hi, "log": log} for k, (kind, lo, hi, log) in space.items()}
        out[m]["weighting"] = {"type": "categorical", "choices": ["unweighted", "weighted"]}
        out[m]["fixed"] = FIXED_PARAMS[m]
    return out


# ---------------------------------------------------------------------------
# Ana akış
# ---------------------------------------------------------------------------
def main(models: list[str], n_trials: int, n_jobs: int, max_trees: int, timeout: float | None,
         out: Path) -> None:
    out.mkdir(parents=True, exist_ok=True)
    optuna.logging.set_verbosity(optuna.logging.WARNING)

    X_tr, y_tr = load_split("train")
    X_va, y_va = load_split("valid")
    X_a, y_a, X_b, y_b = split_valid_ab(X_va, y_va)
    del X_b                                         # B bu betikte kullanılmaz (yalnızca boyutu raporlanır)

    # Eğitimden önce sızıntı denetimi
    assert_no_leakage(FeatureDeriver().fit(X_tr.head(100)).transform(X_tr.head(100)).columns)

    pre = build_preprocessor(scale=False, min_frequency=DEFAULT_MIN_FREQUENCY)
    Z_tr = pre.fit_transform(X_tr)                 # parametreler yalnızca eğitimden
    Z_a = pre.transform(X_a)
    assert not [c for c in Z_tr.columns if is_leaky(c)]

    spw_ratio = float((y_tr == 0).sum() / (y_tr == 1).sum())   # ödenen / batık (eğitim)

    best, started = {}, time.perf_counter()
    for model in models:
        t0 = time.perf_counter()
        objective = make_objective(model, Z_tr, y_tr, Z_a, y_a, spw_ratio, n_jobs, max_trees)
        study = run_study(model, objective, n_trials, timeout)
        tab = trials_table(study, model)
        tab.to_csv(out / f"{model}_trials.csv", index=False, encoding="utf-8")
        best[model] = {**best_record(study, model), "search_seconds": round(time.perf_counter() - t0, 1)}
        (out / f"{model}_best.json").write_text(json.dumps(best[model], indent=2, ensure_ascii=False),
                                               encoding="utf-8")
        plot_history(tab, model, out / f"{model}_history.png")
        print(f"{model:5s} deneme {best[model]['n_trials_complete']:3d}  "
              f"en iyi A ROC-AUC {best[model]['valid_A_roc_auc']:.4f}  ağaç {best[model]['n_trees']:4d}  "
              f"süre {best[model]['search_seconds']:6.1f} sn")

    summary = {
        "task": "T4.2 Optuna hiperparametre araması",
        "git_commit": git_commit(),
        "versions": {"optuna": optuna.__version__, "sklearn": sklearn.__version__,
                     "xgboost": xgb.__version__, "lightgbm": lgb.__version__},
        "data": {"n_train": len(y_tr), "n_valid_A": len(y_a), "n_valid_B": len(y_b),
                 "valid_A": "Ocak–Haziran 2014 (erken durdurma ve Optuna amacı)",
                 "valid_B": "Temmuz–Aralık 2014 (bu betikte kullanılmadı)",
                 "test_set_opened": False},
        "setup": {"sampler": "TPE", "sampler_seed": RANDOM_STATE, "objective": "roc_auc",
                  "objective_set": "valid_A", "direction": "maximize", "n_trials_per_model": n_trials,
                  "timeout_seconds_per_model": timeout, "max_trees": max_trees,
                  "early_stopping_rounds": EARLY_STOPPING_ROUNDS, "early_stopping_set": "valid_A",
                  "n_jobs_model": n_jobs, "n_jobs_study": 1, "random_state": RANDOM_STATE,
                  "scale_pos_weight_ratio_train": spw_ratio,
                  "preprocessing": {"scale": False, "min_frequency": DEFAULT_MIN_FREQUENCY}},
        "search_space": space_for_report(),
        "best": best,
        "total_seconds": round(time.perf_counter() - started, 1),
        "notes": [
            "Amaç değeri, ağaç sayısının da seçildiği A parçasında ölçüldüğü için iyimserdir; ayarlı modelin "
            "T4.1 modeliyle karşılaştırması B parçasında yapılmalıdır (T5.1).",
            "Bu betik model dosyası yazmaz; en iyi parametrelerle yeniden eğitim T5.1'dedir.",
        ],
        "outputs": {m: {"trials": f"{m}_trials.csv", "best": f"{m}_best.json", "figure": f"{m}_history.png"}
                    for m in models},
    }
    (out / "tuning_summary.json").write_text(json.dumps(summary, indent=2, ensure_ascii=False), encoding="utf-8")
    print(f"Çıktılar: {out}")


if __name__ == "__main__":
    ap = argparse.ArgumentParser(description="KrediLens T4.2 Optuna araması")
    ap.add_argument("--model", choices=["xgb", "lgbm", "both"], default="both")
    ap.add_argument("--n-trials", type=int, default=DEFAULT_N_TRIALS)
    ap.add_argument("--n-jobs", type=int, default=4)
    ap.add_argument("--max-trees", type=int, default=DEFAULT_MAX_TREES)
    ap.add_argument("--timeout", type=float, default=None, help="model başına saniye sınırı")
    ap.add_argument("--out", type=Path, default=DEFAULT_OUT)
    a = ap.parse_args()
    main(["xgb", "lgbm"] if a.model == "both" else [a.model], a.n_trials, a.n_jobs, a.max_trees,
         a.timeout, a.out)
