"""KrediLens — T5.2 (2. aşama) ana modelin büro alanlarıyla yeniden eğitimi.

Yöntem:
  - Girdi: BASE_FEATURE_COLS (13) + BUREAU_FEATURE_COLS (20; karar: reports/features/feature_decision.json).
  - Ön işleme: T3.1 hattı + büro alanları için eğitim medyanı ve eksiklik göstergesi (extra_cols); yalnızca eğitimde fit.
  - Model: LightGBM, T4.1 sabit parametreleri (T5.1'de ayarlama kazanç getirmedi; T5.2 analizi de bu ayarla yapıldı),
    ağırlıksız, ağaç sayısı doğrulama A'da erken durdurmayla.
  - Karşılaştırma doğrulama B'de: mevcut ana model (lgbm_unweighted, 13 değişken) ve LR temel çizgisi;
    1.000 eşli yeniden örnekleme. Ana model kuralı T5.1 ile aynı: yeni model ancak %95 alt uç > 0 ise geçer.
  - Model dosyası yeni adla kaydedilir; eski model dosyalarına dokunulmaz (arka uç şeması güncellenene kadar
    13 sütunlu model çalışmaya devam eder).
Test kümesi açılmaz.

Kullanım:
    python -m src.models.train_bureau [--n-boot 1000] [--n-jobs 4]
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
from sklearn.pipeline import Pipeline

from src.data.leakage import BASE_FEATURE_COLS, BUREAU_FEATURE_COLS, assert_no_leakage, is_leaky
from src.evaluation.metrics import (
    bootstrap_ci, evaluate, ks_statistic, paired_bootstrap_diff, roc_auc, roc_points,
)
from src.models.preprocessing import DEFAULT_MIN_FREQUENCY, build_preprocessor, load_split, split_valid_ab
from src.models.train_gbm import (   # ortak şekil stili de yüklenir
    ART_DIR, BASELINE_PATH, EARLY_STOPPING_ROUNDS, FIG_DIR, LGBM_PARAMS, MAX_TREES, MUTED, RANDOM_STATE,
    REPORTS, SERIES, TAB_DIR, TR_AXIS, fit_lgbm, git_commit, tr_num,
)

MODEL_NAME = "lgbm_bureau20"
CURRENT_MAIN = "lgbm_unweighted"
COLORS = {"lr": SERIES["lr"], CURRENT_MAIN: MUTED, MODEL_NAME: SERIES["lgbm"]}
LABELS = {"lr": "Lojistik regresyon (13 değişken)", CURRENT_MAIN: "LightGBM, 13 değişken (T4.1)",
          MODEL_NAME: "LightGBM, 33 değişken (T5.2)"}


def plot_roc(curves: dict, path: Path) -> None:
    fig, ax = plt.subplots(figsize=(6.2, 6.2))
    ax.plot([0, 1], [0, 1], color=MUTED, ls=":", lw=1)
    for key, (roc, auc) in curves.items():
        ax.plot(roc["fpr"], roc["tpr"], color=COLORS[key], lw=2 if key == MODEL_NAME else 1.5,
                ls="-" if key != CURRENT_MAIN else "--", label=f"{LABELS[key]} — ROC-AUC {tr_num(auc)}")
    ax.set_xlim(0, 1); ax.set_ylim(0, 1); ax.set_aspect("equal")
    ax.xaxis.set_major_formatter(TR_AXIS); ax.yaxis.set_major_formatter(TR_AXIS)
    ax.set_xlabel("Yanlış pozitif oranı (ödenen kredilerde)")
    ax.set_ylabel("Doğru pozitif oranı (batık kredilerde)")
    ax.set_title("ROC — doğrulama B (Tem–Ara 2014)")
    ax.legend(loc="lower right", fontsize=8)
    fig.savefig(path, dpi=150, bbox_inches="tight"); plt.close(fig)


def main(n_boot: int, n_jobs: int) -> None:
    for d in (FIG_DIR, TAB_DIR, ART_DIR):
        d.mkdir(parents=True, exist_ok=True)
    X_tr, y_tr = load_split("train")
    X_va, y_va = load_split("valid")
    X_a, y_a, X_b, y_b = split_valid_ab(X_va, y_va)
    sets = {"train": (X_tr, y_tr), "valid": (X_va, y_va), "valid_A": (X_a, y_a), "valid_B": (X_b, y_b)}

    missing_cols = [c for c in BUREAU_FEATURE_COLS if c not in X_tr.columns]
    if missing_cols:
        raise KeyError(f"İşlenmiş veride büro sütunları yok: {missing_cols}; prepare_data.py yeniden çalıştırılmalı.")

    # Eğitimden önce sızıntı denetimi (ham girdiler)
    assert_no_leakage([*BASE_FEATURE_COLS, *BUREAU_FEATURE_COLS])
    pre = build_preprocessor(scale=False, min_frequency=DEFAULT_MIN_FREQUENCY, extra_cols=BUREAU_FEATURE_COLS)
    Z_tr = pre.fit_transform(X_tr)                 # parametreler yalnızca eğitimden
    Z_a = pre.transform(X_a)
    assert not [c for c in Z_tr.columns if is_leaky(c.replace("missingindicator_", ""))]

    t0 = time.perf_counter()
    clf, n_trees, gain = fit_lgbm(Z_tr, y_tr, Z_a, y_a, 1.0, n_jobs)
    secs = time.perf_counter() - t0
    pipe = Pipeline([("pre", pre), ("clf", clf)])
    joblib.dump(pipe, ART_DIR / f"{MODEL_NAME}.joblib")

    preds = {MODEL_NAME: {k: pipe.predict_proba(X)[:, 1] for k, (X, _) in sets.items()}}
    for name, path in [("lr", BASELINE_PATH), (CURRENT_MAIN, ART_DIR / f"{CURRENT_MAIN}.joblib")]:
        m = joblib.load(path)
        preds[name] = {k: m.predict_proba(X)[:, 1] for k, (X, _) in sets.items()}

    info = {
        MODEL_NAME: {"model": "lgbm", "source": "T5.2", "weighting": "unweighted", "scale_pos_weight": 1.0,
                     "n_trees": n_trees, "hit_max_trees": n_trees >= MAX_TREES, "fit_seconds": round(secs, 1),
                     "params": LGBM_PARAMS, "n_input_columns": len(BASE_FEATURE_COLS) + len(BUREAU_FEATURE_COLS),
                     "input_columns": pre.named_steps["derive"].required_columns(),
                     "n_model_features": Z_tr.shape[1], "file": f"models/artifacts/{MODEL_NAME}.joblib"},
        CURRENT_MAIN: {"model": "lgbm", "source": "T4.1", "file": f"models/artifacts/{CURRENT_MAIN}.joblib"},
        "lr": {"model": "lr", "source": "T3.2", "file": "models/artifacts/baseline_logreg.joblib"},
    }

    metrics, rows = {}, []
    for name, p in preds.items():
        metrics[name] = {k: evaluate(sets[k][1], p[k]) for k in sets}
        for k, m in metrics[name].items():
            rows.append({"model": name, "source": info[name]["source"], "set": k,
                         **{c: m[c] for c in ["n", "positive_rate", "mean_pred", "roc_auc", "gini", "ks", "brier",
                                              "log_loss", "ece"]}})
    comp = pd.DataFrame(rows)
    comp["mean_pred_over_observed"] = comp["mean_pred"] / comp["positive_rate"]
    comp.to_csv(TAB_DIR / "bureau_comparison.csv", index=False, encoding="utf-8")
    total = sum(gain.values())
    imp = pd.DataFrame({"feature": list(gain), "gain_share": [g / total for g in gain.values()]}) \
        .sort_values("gain_share", ascending=False)
    imp.to_csv(TAB_DIR / "bureau_feature_importance.csv", index=False, encoding="utf-8")

    two = {"roc_auc": roc_auc, "ks": ks_statistic}
    ci_b = {n: bootstrap_ci(y_b, p["valid_B"], two, n_boot=n_boot, random_state=RANDOM_STATE)
            for n, p in preds.items()}
    diff_vs_lr = {n: paired_bootstrap_diff(y_b, preds[n]["valid_B"], preds["lr"]["valid_B"], two,
                                           n_boot=n_boot, random_state=RANDOM_STATE) for n in (MODEL_NAME, CURRENT_MAIN)}
    diff_vs_main = paired_bootstrap_diff(y_b, preds[MODEL_NAME]["valid_B"], preds[CURRENT_MAIN]["valid_B"], two,
                                         n_boot=n_boot, random_state=RANDOM_STATE)
    switch = diff_vs_main["roc_auc"]["ci_low"] > 0
    selected = MODEL_NAME if switch else CURRENT_MAIN

    plot_roc({n: (roc_points(y_b, preds[n]["valid_B"]), metrics[n]["valid_B"]["roc_auc"])
              for n in ("lr", CURRENT_MAIN, MODEL_NAME)}, FIG_DIR / "roc_bureau.png")

    exp = REPORTS / "features" / "feature_set_comparison.csv"
    exp_auc = None
    if exp.exists():
        e = pd.read_csv(exp).set_index("feature_set")
        exp_auc = float(e.loc["K20_top", "valid_B_roc_auc"]) if "K20_top" in e.index else None

    report = {
        "task": "T5.2 Ana modelin büro alanlarıyla yeniden eğitimi",
        "git_commit": git_commit(),
        "versions": {"sklearn": sklearn.__version__, "lightgbm": lgb.__version__},
        "data": {"n_train": len(y_tr), "n_valid": len(y_va), "n_valid_A": len(y_a), "n_valid_B": len(y_b),
                 "valid_A": "Ocak–Haziran 2014 (erken durdurma)", "valid_B": "Temmuz–Aralık 2014 (değerlendirme)",
                 "test_set_opened": False},
        "setup": {"max_trees": MAX_TREES, "early_stopping_rounds": EARLY_STOPPING_ROUNDS,
                  "early_stopping_set": "valid_A", "n_jobs": n_jobs, "random_state": RANDOM_STATE, "n_boot": n_boot,
                  "preprocessing": {"scale": False, "min_frequency": DEFAULT_MIN_FREQUENCY,
                                    "extra_cols": list(BUREAU_FEATURE_COLS),
                                    "extra_cols_imputation": "eğitim medyanı + eksiklik göstergesi"}},
        "models": info,
        "metrics": metrics,
        "valid_B_bootstrap_ci": ci_b,
        "valid_B_paired_diff_vs_lr": diff_vs_lr,
        "valid_B_paired_diff_vs_current_main": {MODEL_NAME: diff_vs_main},
        "main_model": {"current": CURRENT_MAIN, "selected": selected, "changed": switch,
                       "rule": "Yeni model, mevcut ana modeli yalnızca B ROC-AUC farkının %95 alt ucu > 0 ise geçer."},
        "consistency_with_analysis": {"analysis_K20_valid_B_roc_auc": exp_auc,
                                      "final_valid_B_roc_auc": metrics[MODEL_NAME]["valid_B"]["roc_auc"],
                                      "note": "Analizde aynı 20 alan ayrı bir dönüştürücüyle eklenmişti; sütun sırası "
                                              "farklı olduğundan küçük sapma beklenir."},
        "notes": [
            "Değişken kümesi seçimi A'da yapıldı, B'de teyit edildi; B ana model seçiminde de kullanıldığı için B "
            "ölçütleri hafif iyimserdir. Nihai ölçüm test kümesinde (T8.1).",
            "Büro alanları 2012 ortasından önceki eğitim kredilerinde kayıtlı değildir; bu satırlarda eğitim medyanı "
            "ve eksiklik göstergesi kullanılır. Doğrulama ve test dönemlerinde alanlar doludur.",
            "Arka uç: yeni model 33 ham girdi bekler; API şeması güncellenmeden bu dosyaya geçilmemelidir.",
        ],
        "outputs": {"comparison": "reports/tables/bureau_comparison.csv",
                    "importance": "reports/tables/bureau_feature_importance.csv",
                    "figure": "reports/figures/roc_bureau.png", "model": f"models/artifacts/{MODEL_NAME}.joblib"},
    }
    (REPORTS / "bureau_metrics.json").write_text(json.dumps(report, indent=2, ensure_ascii=False), encoding="utf-8")

    b = comp[comp["set"] == "valid_B"].set_index("model")
    print(f"{MODEL_NAME}: ağaç {n_trees}, model özelliği {Z_tr.shape[1]}, süre {secs:.1f} sn")
    print("Doğrulama B (Tem–Ara 2014):")
    print(b[["roc_auc", "ks", "brier", "ece", "mean_pred_over_observed"]].round(4).to_string())
    r = diff_vs_main["roc_auc"]
    print(f"{MODEL_NAME} − {CURRENT_MAIN}: ROC-AUC {r['diff']:+.4f}  %95 [{r['ci_low']:+.4f}, {r['ci_high']:+.4f}]")
    print(f"Analizdeki K20 B ROC-AUC: {exp_auc}")
    print(f"Ana model: {selected}")


if __name__ == "__main__":
    ap = argparse.ArgumentParser(description="KrediLens T5.2 ana modelin büro alanlarıyla eğitimi")
    ap.add_argument("--n-boot", type=int, default=1000)
    ap.add_argument("--n-jobs", type=int, default=4)
    a = ap.parse_args()
    main(a.n_boot, a.n_jobs)
