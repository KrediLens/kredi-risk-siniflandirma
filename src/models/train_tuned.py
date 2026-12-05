"""KrediLens — T5.1 Optuna'nın en iyi parametreleriyle yeniden eğitim ve T4.1 ile karşılaştırma.

Yöntem (CLAUDE.md T5.1):
  - reports/tuning/{xgb,lgbm}_best.json (T4.2 betiğinin koşusu) okunur; modeller T4.1 ile aynı ön işleme ve
    aynı eğitim fonksiyonlarıyla, doğrulama A'da erken durdurmayla yeniden eğitilir.
  - Denetim: yeniden eğitilen modelin A ROC-AUC'si ve ağaç sayısı Optuna'daki en iyi denemeyle uyuşmalı.
  - Karşılaştırma doğrulama B'de: ayarlı modeller, T4.1 karşılıkları ve LR temel çizgisi; 1.000 eşli yeniden
    örnekleme ile farkların %95 aralığı.
  - Ana model kuralı (önceden konan, temkinli): ayarlı model, mevcut ana modeli yalnızca B ROC-AUC farkının
    %95 aralığının alt ucu > 0 ise geçer; birden çok aday geçerse B ROC-AUC'si en yüksek olan seçilir.
    Hiçbiri geçmezse mevcut ana model kalır.
Test kümesi açılmaz.

Kullanım:
    python -m src.models.train_tuned [--n-boot 1000] [--n-jobs 4] [--current-main lgbm_unweighted]
"""
from __future__ import annotations

import argparse
import json
import time
from pathlib import Path

import joblib
import lightgbm as lgb
import matplotlib.pyplot as plt
import numpy as np
import pandas as pd
import sklearn
import xgboost as xgb
from sklearn.pipeline import Pipeline

from src.data.leakage import assert_no_leakage, is_leaky
from src.evaluation.metrics import bootstrap_ci, evaluate, ks_statistic, paired_bootstrap_diff, roc_auc
from src.models.preprocessing import (
    DEFAULT_MIN_FREQUENCY, PROJECT_ROOT, FeatureDeriver, build_preprocessor, load_split, split_valid_ab,
)
from src.models.train_gbm import (   # train_gbm içe aktarılınca ortak şekil stili de yüklenir
    ART_DIR, BASELINE_PATH, EARLY_STOPPING_ROUNDS, FIG_DIR, INK2, LABELS, MUTED, RANDOM_STATE, REPORTS,
    SERIES, TAB_DIR, TR_AXIS, fit_lgbm, fit_xgb, git_commit, tr_num,
)

TUNING_DIR = REPORTS / "tuning"
FIT_FNS = {"xgb": fit_xgb, "lgbm": fit_lgbm}
SANITY_TOL = 1e-6
DEFAULT_CURRENT_MAIN = "lgbm_unweighted"


# ---------------------------------------------------------------------------
# Yardımcılar
# ---------------------------------------------------------------------------
def load_best(model: str, tuning_dir: Path = TUNING_DIR) -> dict:
    path = tuning_dir / f"{model}_best.json"
    if not path.exists():
        raise FileNotFoundError(f"{path} yok; önce `python -m src.models.tune` çalıştırın.")
    best = json.loads(path.read_text(encoding="utf-8"))
    for k in ("params", "scale_pos_weight", "valid_A_roc_auc", "n_trees", "weighting"):
        if k not in best:
            raise KeyError(f"{path}: '{k}' alanı eksik")
    return best


def check_reproduced(model: str, best: dict, auc_a: float, n_trees: int) -> dict:
    """Yeniden eğitimin Optuna'daki en iyi denemeyi birebir üretip üretmediğini denetler."""
    if n_trees != best["n_trees"] or abs(auc_a - best["valid_A_roc_auc"]) > SANITY_TOL:
        raise RuntimeError(f"{model}: yeniden eğitim Optuna denemesini üretmedi "
                           f"(ağaç {n_trees} / {best['n_trees']}, A ROC-AUC {auc_a:.6f} / "
                           f"{best['valid_A_roc_auc']:.6f})")
    return {"n_trees": n_trees, "valid_A_roc_auc": auc_a, "tolerance": SANITY_TOL, "ok": True}


def choose_main(current: str, candidates: list[str], b_auc: dict[str, float],
                diff_vs_current: dict[str, dict]) -> tuple[str, str]:
    """Temkinli kural: aday, mevcut ana modeli B ROC-AUC farkının %95 alt ucu > 0 ise geçer."""
    passed = [c for c in candidates if diff_vs_current[c]["roc_auc"]["ci_low"] > 0]
    if not passed:
        return current, "Hiçbir ayarlı model mevcut ana modeli B'de anlamlı biçimde geçmedi; mevcut model kalır."
    best = max(passed, key=lambda c: b_auc[c])
    return best, f"{best}, mevcut ana modeli B ROC-AUC'de anlamlı biçimde geçti (%95 alt uç > 0)."


# ---------------------------------------------------------------------------
# Şekil: B ROC-AUC (%95 aralık) ve mevcut ana modele göre eşli fark
# ---------------------------------------------------------------------------
def plot_comparison(order: list[str], ci_b: dict, diff_vs_current: dict, current: str, path: Path) -> None:
    def color(n):
        fam = n.split("_")[0]
        return SERIES.get(fam, MUTED) if n.endswith("_tuned") else MUTED

    def label(n):
        if n == "lr":
            return "Lojistik regresyon (T3.2)"
        fam, kind = n.split("_", 1)
        return f"{LABELS[fam]} — {'ayarlı (T5.1)' if kind == 'tuned' else 'sabit (T4.1)'}"

    fig, (ax1, ax2) = plt.subplots(1, 2, figsize=(12, 0.6 * len(order) + 1.8), sharey=True)
    ys = np.arange(len(order))[::-1]
    for y, n in zip(ys, order):
        r = ci_b[n]["roc_auc"]
        ax1.errorbar(r["value"], y, xerr=[[r["value"] - r["ci_low"]], [r["ci_high"] - r["value"]]],
                     fmt="o", color=color(n), ecolor=color(n), capsize=3, ms=6)
        ax1.text(r["ci_high"], y, f"  {tr_num(r['value'], 4)}", va="center", fontsize=8, color=INK2)
    ax1.set_yticks(ys, [label(n) for n in order])
    ax1.xaxis.set_major_formatter(TR_AXIS)
    ax1.set_xlabel("ROC-AUC (%95 aralık, 1.000 yeniden örnekleme)")
    ax1.set_title("Doğrulama B (Tem–Ara 2014)")
    ax1.grid(axis="y", visible=False)

    ax2.axvline(0, color=MUTED, lw=1, ls="--")
    for y, n in zip(ys, order):
        if n not in diff_vs_current:
            continue
        r = diff_vs_current[n]["roc_auc"]
        ax2.errorbar(r["diff"], y, xerr=[[r["diff"] - r["ci_low"]], [r["ci_high"] - r["diff"]]],
                     fmt="o", color=color(n), ecolor=color(n), capsize=3, ms=6)
        ax2.text(r["ci_high"], y, f"  {tr_num(r['diff'], 4)}", va="center", fontsize=8, color=INK2)
    ax2.xaxis.set_major_formatter(plt.FuncFormatter(lambda v, _: f"{v:+.3f}".replace(".", ",")))
    ax2.set_xlabel(f"ROC-AUC farkı: model − {current} (eşli, %95 aralık)")
    ax2.set_title("Mevcut ana modele göre fark")
    ax2.grid(axis="y", visible=False)
    fig.tight_layout()
    fig.savefig(path, dpi=150, bbox_inches="tight"); plt.close(fig)


# ---------------------------------------------------------------------------
# Ana akış
# ---------------------------------------------------------------------------
def main(n_boot: int, n_jobs: int, current_main: str) -> None:
    for d in (FIG_DIR, TAB_DIR, ART_DIR):
        d.mkdir(parents=True, exist_ok=True)
    summary_path = TUNING_DIR / "tuning_summary.json"
    if not summary_path.exists():
        raise FileNotFoundError(f"{summary_path} yok; önce `python -m src.models.tune` çalıştırın.")
    tuning = json.loads(summary_path.read_text(encoding="utf-8"))
    max_trees = int(tuning["setup"]["max_trees"])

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

    preds, info = {}, {}
    # --- Karşılaştırma modelleri (T3.2, T4.1) -----------------------------------
    for name, path in [("lr", BASELINE_PATH), ("xgb_unweighted", ART_DIR / "xgb_unweighted.joblib"),
                       ("lgbm_unweighted", ART_DIR / "lgbm_unweighted.joblib")]:
        if not path.exists():
            raise FileNotFoundError(f"{path} yok; önce T3.2/T4.1 betiklerini çalıştırın.")
        m = joblib.load(path)
        preds[name] = {k: m.predict_proba(X)[:, 1] for k, (X, _) in sets.items()}
        info[name] = {"model": name.split("_")[0], "source": "T3.2" if name == "lr" else "T4.1",
                      "file": str(path.relative_to(PROJECT_ROOT)).replace("\\", "/")}
    if current_main not in preds:
        raise ValueError(f"Mevcut ana model {current_main!r} karşılaştırma modelleri arasında değil")

    # --- Ayarlı modeller ---------------------------------------------------------
    tuned = []
    for fam in ("xgb", "lgbm"):
        best = load_best(fam)
        name = f"{fam}_tuned"
        t0 = time.perf_counter()
        clf, n_trees, _ = FIT_FNS[fam](Z_tr, y_tr, Z_a, y_a, best["scale_pos_weight"], n_jobs,
                                       params=best["params"], max_trees=max_trees)
        secs = time.perf_counter() - t0
        pipe = Pipeline([("pre", pre), ("clf", clf)])
        preds[name] = {k: pipe.predict_proba(X)[:, 1] for k, (X, _) in sets.items()}
        repro = check_reproduced(name, best, roc_auc(y_a, preds[name]["valid_A"]), n_trees)
        joblib.dump(pipe, ART_DIR / f"{name}.joblib")
        info[name] = {"model": fam, "source": "T5.1", "weighting": best["weighting"],
                      "scale_pos_weight": best["scale_pos_weight"], "n_trees": n_trees,
                      "hit_max_trees": n_trees >= max_trees, "fit_seconds": round(secs, 1),
                      "params": best["params"], "optuna_best_trial": best["best_trial"],
                      "reproduction_check": repro, "file": f"models/artifacts/{name}.joblib"}
        tuned.append(name)
        print(f"{name:11s} ağaç {n_trees:4d}  A ROC-AUC {repro['valid_A_roc_auc']:.4f} (Optuna ile aynı)  "
              f"B ROC-AUC {roc_auc(y_b, preds[name]['valid_B']):.4f}")

    # --- Ölçütler ------------------------------------------------------------------
    metrics, rows = {}, []
    for name, p in preds.items():
        metrics[name] = {k: evaluate(sets[k][1], p[k]) for k in sets}
        for k, m in metrics[name].items():
            rows.append({"model": name, "source": info[name]["source"], "set": k,
                         **{c: m[c] for c in ["n", "positive_rate", "mean_pred", "roc_auc", "gini", "ks",
                                              "brier", "log_loss", "ece"]}})
    comp = pd.DataFrame(rows)
    comp["mean_pred_over_observed"] = comp["mean_pred"] / comp["positive_rate"]
    comp.to_csv(TAB_DIR / "tuned_comparison.csv", index=False, encoding="utf-8")

    two = {"roc_auc": roc_auc, "ks": ks_statistic}
    ci_b = {n: bootstrap_ci(y_b, p["valid_B"], two, n_boot=n_boot, random_state=RANDOM_STATE)
            for n, p in preds.items()}
    diff_vs_lr = {n: paired_bootstrap_diff(y_b, preds[n]["valid_B"], preds["lr"]["valid_B"], two,
                                           n_boot=n_boot, random_state=RANDOM_STATE)
                  for n in preds if n != "lr"}
    diff_vs_t41 = {n: paired_bootstrap_diff(y_b, preds[n]["valid_B"],
                                            preds[f"{n.split('_')[0]}_unweighted"]["valid_B"], two,
                                            n_boot=n_boot, random_state=RANDOM_STATE)
                   for n in tuned}
    diff_vs_current = {n: paired_bootstrap_diff(y_b, preds[n]["valid_B"], preds[current_main]["valid_B"], two,
                                                n_boot=n_boot, random_state=RANDOM_STATE)
                       for n in preds if n != current_main}

    b_auc = {n: metrics[n]["valid_B"]["roc_auc"] for n in preds}
    main_model, reason = choose_main(current_main, tuned, b_auc, diff_vs_current)

    order = ["lr", "xgb_unweighted", "xgb_tuned", "lgbm_unweighted", "lgbm_tuned"]
    plot_comparison(order, ci_b, diff_vs_current, current_main, FIG_DIR / "tuned_vs_t41.png")

    report = {
        "task": "T5.1 Ayarlı modellerle yeniden eğitim",
        "git_commit": git_commit(),
        "versions": {"sklearn": sklearn.__version__, "xgboost": xgb.__version__, "lightgbm": lgb.__version__},
        "data": {"n_train": len(y_tr), "n_valid": len(y_va), "n_valid_A": len(y_a), "n_valid_B": len(y_b),
                 "valid_A": "Ocak–Haziran 2014 (erken durdurma, Optuna amacı)",
                 "valid_B": "Temmuz–Aralık 2014 (değerlendirme, ana model seçimi)",
                 "test_set_opened": False},
        "setup": {"tuning_summary": "reports/tuning/tuning_summary.json", "max_trees": max_trees,
                  "early_stopping_rounds": EARLY_STOPPING_ROUNDS, "early_stopping_set": "valid_A",
                  "n_jobs": n_jobs, "random_state": RANDOM_STATE, "n_boot": n_boot,
                  "preprocessing": {"scale": False, "min_frequency": DEFAULT_MIN_FREQUENCY}},
        "models": info,
        "metrics": metrics,
        "valid_B_bootstrap_ci": ci_b,
        "valid_B_paired_diff_vs_lr": diff_vs_lr,
        "valid_B_paired_diff_tuned_vs_t41": diff_vs_t41,
        "valid_B_paired_diff_vs_current_main": diff_vs_current,
        "main_model": {"current": current_main, "selected": main_model, "changed": main_model != current_main,
                       "rule": "Ayarlı model, mevcut ana modeli yalnızca B ROC-AUC farkının %95 alt ucu > 0 ise "
                               "geçer; birden çok aday geçerse B ROC-AUC en yüksek olan.",
                       "reason": reason},
        "notes": [
            "A'daki ölçütler iyimserdir: hem ağaç sayısı hem parametreler A'da seçildi. Karşılaştırma B'dedir.",
            "B, ana model seçiminde kullanıldığı için B ölçütleri de hafif iyimserdir; nihai ölçüm test "
            "kümesinde (T8.1) yapılır.",
            "Optuna araması model başına 10 denemedir (donanım sınırı); daha uzun arama farklı sonuç verebilir.",
        ],
        "outputs": {"comparison": "reports/tables/tuned_comparison.csv",
                    "figure": "reports/figures/tuned_vs_t41.png",
                    "models": [f"models/artifacts/{n}.joblib" for n in tuned]},
    }
    (REPORTS / "tuned_metrics.json").write_text(json.dumps(report, indent=2, ensure_ascii=False), encoding="utf-8")

    b = comp[comp["set"] == "valid_B"].set_index("model")
    print("\nDoğrulama B (Tem–Ara 2014):")
    print(b[["roc_auc", "ks", "brier", "ece", "mean_pred_over_observed"]].round(4).to_string())
    for n, d in diff_vs_t41.items():
        r = d["roc_auc"]
        print(f"{n:11s} − T4.1 karşılığı: ROC-AUC {r['diff']:+.4f}  %95 [{r['ci_low']:+.4f}, {r['ci_high']:+.4f}]")
    for n in tuned:
        r = diff_vs_current[n]["roc_auc"]
        print(f"{n:11s} − {current_main}: ROC-AUC {r['diff']:+.4f}  %95 [{r['ci_low']:+.4f}, {r['ci_high']:+.4f}]")
    print(f"Ana model: {main_model}  ({reason})")


if __name__ == "__main__":
    ap = argparse.ArgumentParser(description="KrediLens T5.1 ayarlı modellerle yeniden eğitim")
    ap.add_argument("--n-boot", type=int, default=1000)
    ap.add_argument("--n-jobs", type=int, default=4)
    ap.add_argument("--current-main", default=DEFAULT_CURRENT_MAIN)
    a = ap.parse_args()
    main(a.n_boot, a.n_jobs, a.current_main)
