"""KrediLens — T6.1 karşılaştırma protokolü: model ile kurum notu (A–G), aynı red oranında.

Protokol (CLAUDE.md T6.1; test açılışında T8.1'de AYNEN uygulanır, burada doğrulamada prova edilir):
  - Model ve eşikler dondurulmuştur: models/artifacts/model_card.json (dosya SHA-256'sı ve `thresholds`). Kayıp oranı
    (LGD) kartta yazan eğitim değeridir; burada eğitimden yeniden hesaplanıp kartla uyuştuğu denetlenir.
  - Model, yüksek eşiğinin üstündekileri reddeder (p ≥ high). Kurum notu AYNI red oranında en kötü nottan (G) başlayarak
    reddeder; sınırdaki not sınıfında orantılı pay alınır (src/evaluation/profit.py, grade_reject_weights).
  - Ölçütler: ROC-AUC, KS (kurum notu 1..7 sıra puanı olarak; src/evaluation/grade_benchmark.py encode_grade) ve
    1.000 $ anapara başına net kâr (T5.3 tanımı). Fark = model − kurum notu.
  - 1.000 EŞLİ yeniden örnekleme (random_state=42): her örneklemde aynı kayıtlar iki puanlayıcıya da verilir; not
    tarafının red oranı her örneklemde modelin o örneklemdeki red oranına eşitlenir. %95 yüzdelik aralık.
  - ROC-AUC farkı için ayrıca DeLong sınaması (ilişkili iki ROC eğrisi; bağlar orta sıra ile). Denetim amaçlıdır:
    yeniden örnekleme aralığı ile DeLong aralığının aynı sonuca varması beklenir.
  - Karar kuralı (H4, test kümesi için önceden yazılır): ROC-AUC farkının VE net kâr farkının %95 alt ucu > 0 ise H4
    desteklenir; DeLong tek yönlü p < 0,05 ROC-AUC sonucunu teyit etmelidir. Biri sağlanmazsa H4 desteklenmez.
  - Prova kümeleri: doğrulama B (eşiklerin seçildiği küme; net kâr farkı bu yüzden iyimser yanlıdır) ve bilgi için
    doğrulama A (eşik seçimine girmedi; Platt kalibratörü A'da uyduruldu).
Test kümesi açılmaz: veri yalnızca load_split / load_grade_benchmark / load_monetary ile (train, valid) okunur.

Kullanım:
    python -m src.evaluation.compare [--n-boot 1000]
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
from scipy.stats import norm, rankdata

from src.data.leakage import BENCHMARK_COL, ID_COL
from src.evaluation.grade_benchmark import encode_grade, load_grade_benchmark
from src.evaluation.metrics import _resample_indices, ks_statistic, roc_auc
from src.evaluation.profit import (
    attach, good_income, grade_reject_weights, lgd_from_frame, load_model, load_monetary,
    model_reject_weights, weighted_outcome,
)
from src.models.calibrate import MODEL_CARD_JSON
from src.models.preprocessing import PROJECT_ROOT, load_split, split_valid_ab
from src.models.train_gbm import FIG_DIR, INK2, MUTED, REPORTS, TAB_DIR, TR_AXIS, git_commit, tr_num

RANDOM_STATE = 42
ALPHA = 0.05
LGD_TOL = 1e-9
METRICS = ["roc_auc", "ks", "net_profit"]
METRIC_LABELS = {"roc_auc": "ROC-AUC farkı", "ks": "KS farkı", "net_profit": "Net kâr farkı (\\$ / 1.000 \\$)"}
OUT_JSON = REPORTS / "compare_metrics.json"
DECISION_RULE = {
    "h4_supported_if": "roc_auc.ci_low > 0 VE net_profit.ci_low > 0 (eşli yeniden örnekleme, %95)",
    "delong_check": "DeLong tek yönlü p < 0,05 (H1: model ROC-AUC > kurum notu ROC-AUC)",
    "ks": "raporlanır; karar kuralına girmez",
    "applies_to": "test kümesi (T8.1); doğrulamadaki sonuç yalnızca provadır",
}


# ---------------------------------------------------------------------------
# DeLong sınaması (Sun & Xu 2014 hızlı algoritması)
# ---------------------------------------------------------------------------
def _structural_components(y, scores: np.ndarray) -> tuple[np.ndarray, np.ndarray, np.ndarray]:
    """scores: (k, n). AUC'ler ile pozitif (V10) ve negatif (V01) yapısal bileşenleri döndürür."""
    y = np.asarray(y).astype(int)
    pos, neg = scores[:, y == 1], scores[:, y == 0]
    m, n = pos.shape[1], neg.shape[1]
    if m == 0 or n == 0:
        raise ValueError("DeLong için iki sınıf da gerekli")
    tx = np.apply_along_axis(rankdata, 1, pos)
    ty = np.apply_along_axis(rankdata, 1, neg)
    tz = np.apply_along_axis(rankdata, 1, np.hstack([pos, neg]))
    aucs = (tz[:, :m].sum(axis=1) / m - (m + 1) / 2) / n
    v10 = (tz[:, :m] - tx) / n          # her pozitif için: kendisinden düşük puanlı negatif payı
    v01 = 1 - (tz[:, m:] - ty) / m      # her negatif için: kendisinden yüksek puanlı pozitif payı
    return aucs, v10, v01


def delong_test(y, s1, s2, alpha: float = ALPHA) -> dict:
    """İlişkili iki ROC-AUC'nin farkı (s1 − s2) için DeLong sınaması."""
    scores = np.vstack([np.asarray(s1, float), np.asarray(s2, float)])
    aucs, v10, v01 = _structural_components(y, scores)
    m, n = v10.shape[1], v01.shape[1]
    cov = np.cov(v10) / m + np.cov(v01) / n
    var = float(cov[0, 0] + cov[1, 1] - 2 * cov[0, 1])
    diff = float(aucs[0] - aucs[1])
    se = float(np.sqrt(max(var, 0.0)))
    z = diff / se if se > 0 else (0.0 if diff == 0 else np.sign(diff) * np.inf)
    q = norm.ppf(1 - alpha / 2)
    return {"auc_1": float(aucs[0]), "auc_2": float(aucs[1]), "diff": diff, "se": se, "z": float(z),
            "p_two_sided": float(2 * norm.sf(abs(z))), "p_one_sided_greater": float(norm.sf(z)),
            "ci_low": diff - q * se, "ci_high": diff + q * se, "alpha": alpha}


# ---------------------------------------------------------------------------
# Eşli yeniden örnekleme
# ---------------------------------------------------------------------------
def point_comparison(y, p, grade, income, amount, lgd: float, t_high: float) -> dict:
    """Tek örneklemde model − kurum notu: ROC-AUC, KS, aynı red oranında net kâr."""
    y = np.asarray(y).astype(int)
    rank = encode_grade(grade)
    w_m = model_reject_weights(p, t_high)
    r = float(w_m.mean())
    mo = weighted_outcome(y, income, amount, lgd, w_m)
    gr = weighted_outcome(y, income, amount, lgd, grade_reject_weights(grade, r))
    return {
        "reject_rate": r,
        "model": {"roc_auc": roc_auc(y, p), "ks": ks_statistic(y, p), **mo},
        "grade": {"roc_auc": roc_auc(y, rank), "ks": ks_statistic(y, rank), **gr},
    }


def paired_bootstrap(y, p, grade, income, amount, lgd: float, t_high: float, n_boot: int = 1000,
                     random_state: int = RANDOM_STATE) -> pd.DataFrame:
    """Her örneklemde aynı kayıtlar; not tarafı o örneklemdeki model red oranına eşitlenir."""
    y = np.asarray(y).astype(int)
    p = np.asarray(p, float)
    grade = np.asarray(grade)
    rank = encode_grade(grade)
    income = np.asarray(income, float)
    amount = np.asarray(amount, float)
    rows = []
    for idx in _resample_indices(len(y), n_boot, random_state):
        yb = y[idx]
        if yb.min() == yb.max():
            continue
        pb, gb, rb = p[idx], grade[idx], rank[idx]
        w_m = model_reject_weights(pb, t_high)
        r = float(w_m.mean())
        mo = weighted_outcome(yb, income[idx], amount[idx], lgd, w_m)
        gr = weighted_outcome(yb, income[idx], amount[idx], lgd, grade_reject_weights(gb, r))
        rows.append({"reject_rate": r,
                     "roc_auc": roc_auc(yb, pb) - roc_auc(yb, rb),
                     "ks": ks_statistic(yb, pb) - ks_statistic(yb, rb),
                     "net_profit": mo["net_profit"] - gr["net_profit"]})
    return pd.DataFrame(rows)


def summarize(point: dict, boot: pd.DataFrame, alpha: float = ALPHA) -> dict:
    out = {}
    for k in METRICS:
        vals = boot[k].to_numpy()
        lo, hi = np.percentile(vals, [100 * alpha / 2, 100 * (1 - alpha / 2)])
        out[k] = {"model": point["model"][k], "grade": point["grade"][k],
                  "diff": point["model"][k] - point["grade"][k], "ci_low": float(lo), "ci_high": float(hi),
                  "share_diff_le_0": float((vals <= 0).mean()), "n_boot": int(len(vals)), "alpha": alpha}
    return out


def decide(summary: dict, delong: dict, alpha: float = ALPHA) -> dict:
    auc_ok = summary["roc_auc"]["ci_low"] > 0
    profit_ok = summary["net_profit"]["ci_low"] > 0
    delong_ok = delong["p_one_sided_greater"] < alpha
    boot_ci_excl0 = summary["roc_auc"]["ci_low"] > 0 or summary["roc_auc"]["ci_high"] < 0
    delong_ci_excl0 = delong["ci_low"] > 0 or delong["ci_high"] < 0
    return {"roc_auc_ci_low_gt_0": auc_ok, "net_profit_ci_low_gt_0": profit_ok, "delong_one_sided_lt_alpha": delong_ok,
            "bootstrap_and_delong_agree": bool(boot_ci_excl0 == delong_ci_excl0),
            "h4_supported": bool(auc_ok and profit_ok and delong_ok)}


# ---------------------------------------------------------------------------
# Veri
# ---------------------------------------------------------------------------
def scored_validation(model) -> dict[str, pd.DataFrame]:
    """Doğrulama A ve B: önce tahmin (yalnızca model sütunları), sonra id ile parasal tutar ve not."""
    X_va, y_va = load_split("valid")
    X_a, y_a, X_b, y_b = split_valid_ab(X_va, y_va)
    mon = load_monetary("valid")
    mon = mon.assign(**{ID_COL: mon[ID_COL].astype(str)})
    bench = load_grade_benchmark("valid")[[ID_COL, BENCHMARK_COL]]
    bench = bench.assign(**{ID_COL: bench[ID_COL].astype(str)})
    parts = {}
    for name, X, y in (("valid_A", X_a, y_a), ("valid_B", X_b, y_b)):
        df = pd.DataFrame({ID_COL: X[ID_COL].astype(str).to_numpy(), "y": y.to_numpy().astype(int),
                           "p": model.predict_proba(X)[:, 1]})
        df = attach(attach(df, mon, "parasal tutar"), bench, "kurum notu")
        df["income"] = good_income(df["funded_amnt"], df["total_pymnt"])
        parts[name] = df
    return parts


def frozen_lgd(card: dict) -> tuple[float, dict]:
    """Kartta yazan LGD; eğitimden yeniden hesaplanıp uyuştuğu denetlenir."""
    info = card.get("thresholds_info") or {}
    if "lgd_assumption" not in info:
        raise RuntimeError("Model kartında thresholds_info.lgd_assumption yok; önce `python -m src.evaluation.profit`.")
    X_tr, y_tr = load_split("train")
    tr = pd.DataFrame({ID_COL: X_tr[ID_COL].astype(str).to_numpy(), "target": y_tr.to_numpy()})
    del X_tr
    mon = load_monetary("train")
    tr = attach(tr, mon.assign(**{ID_COL: mon[ID_COL].astype(str)}), "parasal tutar (train)")
    recomputed = lgd_from_frame(tr, "target")
    frozen = float(info["lgd_assumption"])
    if abs(recomputed - frozen) > LGD_TOL:
        raise RuntimeError(f"Eğitimden hesaplanan LGD ({recomputed}) kartla ({frozen}) uyuşmuyor")
    return frozen, {"frozen": frozen, "recomputed": recomputed, "tolerance": LGD_TOL}


# ---------------------------------------------------------------------------
# Şekil
# ---------------------------------------------------------------------------
def plot_bootstrap(boot: pd.DataFrame, summary: dict, title_set: str, path: Path) -> None:
    fig, axes = plt.subplots(1, 3, figsize=(13, 3.8))
    for ax, k in zip(axes, METRICS):
        s = summary[k]
        ax.hist(boot[k], bins=40, color=MUTED, edgecolor="white", linewidth=0.5)
        ax.axvline(0, color=INK2, lw=1)
        ax.axvspan(s["ci_low"], s["ci_high"], color="#1baf7a", alpha=0.15, lw=0)
        ax.axvline(s["diff"], color="#1baf7a", lw=2)
        nd = 2 if k == "net_profit" else 4
        ax.set_title(METRIC_LABELS[k])
        ax.set_xlabel(f"fark {tr_num(s['diff'], nd)}  [%95: {tr_num(s['ci_low'], nd)}; {tr_num(s['ci_high'], nd)}]")
        ax.xaxis.set_major_formatter(TR_AXIS)
        ax.set_yticks([])
    axes[0].set_ylabel("Örneklem sayısı")
    fig.suptitle(f"Model − kurum notu, aynı red oranında, 1.000 eşli örneklem ({title_set})", x=0.01, ha="left",
                 fontsize=12, fontweight="bold")
    fig.tight_layout()
    fig.savefig(path, dpi=150)
    plt.close(fig)


# ---------------------------------------------------------------------------
# Ana akış
# ---------------------------------------------------------------------------
def main(card_path: Path, n_boot: int) -> None:
    for d in (FIG_DIR, TAB_DIR):
        d.mkdir(parents=True, exist_ok=True)
    model, card, sha = load_model(card_path)
    th = card.get("thresholds") or {}
    if "high" not in th:
        raise RuntimeError("Model kartında eşik yok; önce `python -m src.evaluation.profit` (T5.3).")
    t_high = float(th["high"])
    lgd, lgd_check = frozen_lgd(card)

    parts = scored_validation(model)
    results = {}
    for name, df in parts.items():
        t0 = time.time()
        args = (df["y"], df["p"], df[BENCHMARK_COL], df["income"], df["funded_amnt"], lgd, t_high)
        point = point_comparison(*args)
        boot = paired_bootstrap(*args, n_boot=n_boot, random_state=RANDOM_STATE)
        boot.to_csv(TAB_DIR / f"compare_bootstrap_{name.split('_')[1]}.csv", index=False, encoding="utf-8")
        summ = summarize(point, boot)
        dl = delong_test(df["y"], df["p"], encode_grade(df[BENCHMARK_COL]))
        results[name] = {"n": int(len(df)), "default_rate": float(df["y"].mean()), "point": point,
                         "paired_bootstrap": summ,
                         "reject_rate_bootstrap": {"mean": float(boot["reject_rate"].mean()),
                                                   "ci_low": float(boot["reject_rate"].quantile(ALPHA / 2)),
                                                   "ci_high": float(boot["reject_rate"].quantile(1 - ALPHA / 2))},
                         "delong_roc_auc": dl, "decision_rehearsal": decide(summ, dl),
                         "seconds": round(time.time() - t0, 1)}
        plot_bootstrap(boot, summ, {"valid_A": "doğrulama A", "valid_B": "doğrulama B"}[name],
                       FIG_DIR / f"compare_bootstrap_{name.split('_')[1]}.png")

    rows = [{"set": s, "metric": k, **{kk: v for kk, v in r["paired_bootstrap"][k].items()}}
            for s, r in results.items() for k in METRICS]
    pd.DataFrame(rows).to_csv(TAB_DIR / "compare_summary.csv", index=False, encoding="utf-8")

    rep = {
        "task": "T6.1 Karşılaştırma protokolü (doğrulamada prova)",
        "git_commit": git_commit(),
        "generated_on": date.today().isoformat(),
        "model": {"version": card["model_version"], "file": card["model_file"], "sha256": sha},
        "frozen": {"thresholds": th, "lgd": lgd_check},
        "protocol": {
            "scorers": {"model": "kalibre olasılık p", "grade": "kurum notu A–G → 1..7 sıra puanı (ROC-AUC, KS)"},
            "same_reject_rate": "model p ≥ high; not G'den A'ya, sınır sınıfta orantılı pay; her örneklemde yeniden "
                                "eşitlenir",
            "metrics": METRICS, "diff": "model − kurum notu", "n_boot": n_boot, "paired": True,
            "random_state": RANDOM_STATE, "ci": "yüzdelik, %95",
            "delong": "Sun & Xu (2014) hızlı DeLong; bağlar orta sıra; iki yönlü ve tek yönlü (model > not) p",
            "decision_rule": DECISION_RULE,
        },
        "results": results,
        "notes": [
            "Doğrulama B eşiklerin seçildiği kümedir; net kâr farkı B'de iyimser yanlıdır. A eşik seçimine girmemiştir "
            "(Platt kalibratörü A'da uyduruldu; tekdüze olduğundan ROC-AUC ve KS'yi etkilemez).",
            "Bu sonuçlar H4 için kanıt değildir; protokol testte (T8.1) aynen uygulanır.",
            "KS'nin yeniden örnekleme dağılımı en büyük farkın seçilmesi nedeniyle yanlı olabilir; karar kuralına girmez.",
        ],
        "data": {"test_set_opened": False},
        "outputs": {"summary": "reports/tables/compare_summary.csv",
                    "bootstrap": ["reports/tables/compare_bootstrap_A.csv", "reports/tables/compare_bootstrap_B.csv"],
                    "figures": ["reports/figures/compare_bootstrap_A.png", "reports/figures/compare_bootstrap_B.png"]},
    }
    OUT_JSON.write_text(json.dumps(rep, indent=2, ensure_ascii=False), encoding="utf-8")

    for name, r in results.items():
        print(f"{name}: n={r['n']}  red oranı {r['point']['reject_rate']:.4f}  ({r['seconds']} sn)")
        for k, s in r["paired_bootstrap"].items():
            print(f"  {k:10s} model {s['model']:.4f}  not {s['grade']:.4f}  fark {s['diff']:+.4f}  "
                  f"[%95 {s['ci_low']:+.4f}; {s['ci_high']:+.4f}]")
        d = r["delong_roc_auc"]
        print(f"  DeLong ROC-AUC fark {d['diff']:+.4f}  [{d['ci_low']:+.4f}; {d['ci_high']:+.4f}]  "
              f"p(tek yönlü)={d['p_one_sided_greater']:.2e}")
        print(f"  Karar provası: {r['decision_rehearsal']}")
    print(f"Yazıldı: {OUT_JSON.relative_to(PROJECT_ROOT)}")


if __name__ == "__main__":
    ap = argparse.ArgumentParser(description="KrediLens T6.1 model–kurum notu karşılaştırma protokolü")
    ap.add_argument("--card", type=Path, default=MODEL_CARD_JSON)
    ap.add_argument("--n-boot", type=int, default=1000)
    a = ap.parse_args()
    main(a.card, a.n_boot)
