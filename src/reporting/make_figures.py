"""KrediLens — T7.5 final şekil ve tablo betiği.

Betik yalnızca reports/ altındaki ölçüt dosyalarını okur; model, veri kümesi ya da kilitli test dosyası YÜKLEMEZ.
İki adım:
  1) Düzenli tablolar: her şeklin beslendiği tablo önce kurulur ve reports/final/<kaynak>/tables/ altına yazılır.
       --source valid: tablolar önceki görevlerin ölçüt dosyalarından kurulur (doğrulama 2014; B = Tem–Ara).
       --source test : tablolar reports/test/<tablo>.csv dosyalarından okunur. Bu dosyaları açılışta
                       src/evaluation/final_test.py (T8.2) TABLES içindeki sütunlarla yazar (sözleşme). Eksik dosya ya
                       da sütun varsa betik hepsini sayıp durur; doğrulama dosyalarına geri dönmez.
  2) Şekiller: yalnızca bu tablolardan, aynı stil ve 150 dpi ile (src/reporting/style.py).
Her çıktının kaynak dosyaları ve SHA-256'ları reports/final/<kaynak>/manifest.json'a yazılır.
Dondurulmuş eşikler her iki kipte de reports/freeze/freeze_manifest.json'dan okunur.

Kullanım:
    python -m src.reporting.make_figures --source valid
    python -m src.reporting.make_figures --source test      # yalnızca test açıldıktan sonra
"""
from __future__ import annotations

import argparse
import hashlib
import json
import subprocess
from datetime import date
from pathlib import Path

import matplotlib.pyplot as plt
import numpy as np
import pandas as pd

from src.reporting import style as S

PROJECT_ROOT = Path(__file__).resolve().parents[2]
REPORTS = PROJECT_ROOT / "reports"
FREEZE_MANIFEST = Path("freeze") / "freeze_manifest.json"     # reports/ altına göre

MODES = {
    "valid": {"set_label": "Doğrulama B (Tem–Ara 2014)", "quarters_label": "Doğrulama 2014 çeyrekleri",
              "note": "Doğrulama provası: eşikler B'de seçildi, kâr sonuçları iyimser; test kümesi açılmadı."},
    "test": {"set_label": "Test 2015", "quarters_label": "Test 2015 çeyrekleri",
             "note": "Test kümesi (2015) sonuçları; dondurulmuş model, eşikler ve protokol."},
}

# Düzenli tabloların sütunları = final_test.py ile sözleşme. valid_only tablolar test kipinde aranmaz.
TABLES = {
    "t01_model_arms": dict(columns=["model", "label", "is_main", "n", "roc_auc", "roc_auc_ci_low", "roc_auc_ci_high",
                                    "ks", "ks_ci_low", "ks_ci_high", "brier", "ece"], valid_only=False),
    "t02_calibration": dict(columns=["variant", "deployed", "n", "positive_rate", "mean_pred", "roc_auc", "brier",
                                     "log_loss", "ece"], valid_only=False),
    "t03_reliability": dict(columns=["bin", "bin_low", "bin_high", "n", "mean_pred", "observed"], valid_only=False),
    "t04_grade_compare": dict(columns=["metric", "model", "grade", "diff", "ci_low", "ci_high", "share_diff_le_0",
                                       "n_boot", "reject_rate", "delong_ci_low", "delong_ci_high",
                                       "delong_p_one_sided"], valid_only=False),
    "t05_grade_bootstrap": dict(columns=["reject_rate", "roc_auc", "ks", "net_profit"], valid_only=False),
    "t06_risk_groups": dict(columns=["group", "n", "share", "observed_default_rate", "mean_pred",
                                     "principal_share"], valid_only=False),
    "t07_quarters": dict(columns=["quarter", "n", "default_rate", "mean_pred", "roc_auc", "roc_auc_ci_low",
                                  "roc_auc_ci_high", "ks", "ece", "share_Düşük", "share_Orta", "share_Yüksek",
                                  "default_rate_Düşük", "default_rate_Orta", "default_rate_Yüksek", "score_psi"],
                         valid_only=False),
    "t08_profit_curve": dict(columns=["threshold", "reject_rate", "net_profit", "net_profit_realized"],
                             valid_only=False),
    "t09_monetary_policies": dict(columns=["policy", "n", "reject_rate", "interest_income_per_1000",
                                           "avoided_loss_assumed_per_1000", "foregone_income_per_1000",
                                           "net_profit_assumed_per_1000", "net_profit_realized_per_1000",
                                           "accepted_default_rate"], valid_only=False),
    "t10_monetary_diffs": dict(columns=["comparison", "lgd_basis", "diff_per_1000", "ci_low", "ci_high",
                                        "share_le_0"], valid_only=False),
    "t11_threshold_sensitivity": dict(columns=["lgd", "is_frozen_lgd", "best_threshold", "best_reject_rate",
                                               "best_net_profit", "frozen_threshold", "frozen_net_profit",
                                               "gap_best_minus_frozen", "frozen_minus_accept_all",
                                               "A_frozen_minus_accept_all"], valid_only=True),
    "t12_low_rule_quarters": dict(columns=["quarter", "n", "low_default_rate", "low_default_rate_ci_low",
                                           "low_default_rate_ci_high", "max_rate", "rule_met"], valid_only=True),
    "t13_psi_features": dict(columns=["feature", "kind", "ref_missing_share", "cur_missing_share_2014", "psi_2014",
                                      "psi_quarter_max", "psi_observed_2014", "psi_observed_quarter_max"],
                             valid_only=True),
}
HYPOTHESES_TABLE = "t00_hypotheses"

ARM_LABELS = {"lr": "Lojistik regresyon (13 girdi)", "lgbm_unweighted": "LightGBM (13 girdi)",
              "lgbm_bureau20": "LightGBM + 20 büro alanı"}
POLICY_LABELS = {"accept_all": "Tümünü kabul", "model": "Model", "grade": "Kurum notu"}
POLICY_COLORS = {"accept_all": S.NEUTRAL, "model": S.MODEL, "grade": S.GRADE}
METRIC_LABELS = {"roc_auc": "ROC-AUC farkı", "ks": "KS farkı", "net_profit": "Net kâr farkı ($ / 1.000 $)"}
H3_TARGET, H5_REQUIRED, ALPHA = 0.70, 3.0, 0.05


# ---------------------------------------------------------------------------
# Yardımcılar
# ---------------------------------------------------------------------------
def sha256(path: Path) -> str:
    h = hashlib.sha256()
    with open(path, "rb") as f:
        for chunk in iter(lambda: f.read(1 << 20), b""):
            h.update(chunk)
    return h.hexdigest()


def git_commit() -> str | None:
    try:
        return subprocess.run(["git", "rev-parse", "HEAD"], cwd=PROJECT_ROOT, capture_output=True, text=True,
                              check=True).stdout.strip()
    except Exception:
        return None


def _json(path: Path) -> dict:
    return json.loads(path.read_text(encoding="utf-8"))


def _rel(path: Path) -> str:
    try:
        return path.resolve().relative_to(PROJECT_ROOT).as_posix()
    except ValueError:
        return path.as_posix()


# ---------------------------------------------------------------------------
# Doğrulama kipi: düzenli tabloları önceki görevlerin ölçüt dosyalarından kurma
# Her yükleyici (tablo, kaynak dosyalar) döndürür. Kaynak yolları reports/ köküne göredir.
# ---------------------------------------------------------------------------
def _v_model_arms(r: Path):
    src = [r / "bureau_metrics.json", r / "tables" / "bureau_comparison.csv"]
    meta = _json(src[0])
    tab = pd.read_csv(src[1])
    tab = tab[tab["set"] == "valid_B"].copy()
    ci = meta["valid_B_bootstrap_ci"]
    for m in ("roc_auc", "ks"):
        tab[f"{m}_ci_low"] = tab["model"].map(lambda k: ci[k][m]["ci_low"])
        tab[f"{m}_ci_high"] = tab["model"].map(lambda k: ci[k][m]["ci_high"])
    tab["label"] = tab["model"].map(ARM_LABELS).fillna(tab["model"])
    tab["is_main"] = tab["model"] == meta["main_model"]["selected"]
    return tab, src


def _v_calibration(r: Path):
    src = [r / "calibration_metrics.json", r / "tables" / "calibration_comparison.csv"]
    selected = _json(src[0])["selected"]
    tab = pd.read_csv(src[1])
    tab = tab[tab["set"] == "valid_B"].copy()
    tab["deployed"] = tab["variant"] == selected
    return tab, src


def _v_reliability(r: Path):
    src = [r / "calibration_metrics.json", r / "tables" / "reliability_B.csv"]
    selected = _json(src[0])["selected"]
    tab = pd.read_csv(src[1])
    return tab[tab["variant"] == selected].copy(), src


def _v_grade_compare(r: Path):
    src = [r / "compare_metrics.json"]
    res = _json(src[0])["results"]["valid_B"]
    dl = res["delong_roc_auc"]
    rows = []
    for metric, d in res["paired_bootstrap"].items():
        rows.append({"metric": metric, **{k: d[k] for k in ["model", "grade", "diff", "ci_low", "ci_high",
                                                            "share_diff_le_0", "n_boot"]},
                     "reject_rate": res["point"]["reject_rate"],
                     "delong_ci_low": dl["ci_low"] if metric == "roc_auc" else np.nan,
                     "delong_ci_high": dl["ci_high"] if metric == "roc_auc" else np.nan,
                     "delong_p_one_sided": dl["p_one_sided_greater"] if metric == "roc_auc" else np.nan})
    return pd.DataFrame(rows), src


def _v_grade_bootstrap(r: Path):
    src = [r / "tables" / "compare_bootstrap_B.csv"]
    return pd.read_csv(src[0]), src


def _v_risk_groups(r: Path):
    src = [r / "tables" / "risk_groups.csv"]
    tab = pd.read_csv(src[0])
    return tab[tab["set"] == "valid_B"].copy(), src


def _v_quarters(r: Path):
    src = [r / "tables" / "stability_quarters.csv", r / "tables" / "psi_score.csv"]
    tab = pd.read_csv(src[0])
    psi = pd.read_csv(src[1]).set_index("current")["psi"]
    tab["score_psi"] = tab["quarter"].map(psi)              # referans çeyrek (Ç1) boş kalır
    return tab, src


def _v_profit_curve(r: Path):
    src = [r / "tables" / "profit_curve_B.csv"]
    return pd.read_csv(src[0]), src


def _v_monetary_policies(r: Path):
    src = [r / "tables" / "monetary_policies.csv"]
    tab = pd.read_csv(src[0])
    return tab[tab["set"] == "valid_B"].copy(), src


def _v_monetary_diffs(r: Path):
    src = [r / "monetary_metrics.json"]
    res = _json(src[0])["results"]["valid_B"]
    rows = []
    for comp in ("model_minus_accept_all", "model_minus_grade"):
        for basis in ("assumed", "realized"):
            b = res["bootstrap_per_1000"][f"{comp}_{basis}"]
            rows.append({"comparison": comp, "lgd_basis": basis,
                         "diff_per_1000": res["impact"][comp][f"net_profit_{basis}_per_1000"],
                         "ci_low": b["ci_low"], "ci_high": b["ci_high"], "share_le_0": b["share_le_0"]})
    return pd.DataFrame(rows), src


def _v_csv(name: str):
    def load(r: Path):
        src = [r / "tables" / f"{name}.csv"]
        return pd.read_csv(src[0]), src
    return load


VALID_LOADERS = {
    "t01_model_arms": _v_model_arms, "t02_calibration": _v_calibration, "t03_reliability": _v_reliability,
    "t04_grade_compare": _v_grade_compare, "t05_grade_bootstrap": _v_grade_bootstrap,
    "t06_risk_groups": _v_risk_groups, "t07_quarters": _v_quarters, "t08_profit_curve": _v_profit_curve,
    "t09_monetary_policies": _v_monetary_policies, "t10_monetary_diffs": _v_monetary_diffs,
    "t11_threshold_sensitivity": _v_csv("threshold_sensitivity"),
    "t12_low_rule_quarters": _v_csv("low_rule_quarters"), "t13_psi_features": _v_csv("psi_features"),
}


def load_tables(source: str, reports: Path = REPORTS, test_dir: Path | None = None):
    """Düzenli tabloları kurar. Dönüş: (tablolar, tablo başına kaynak dosyalar). Şema uyuşmazlığında durur."""
    if source not in MODES:
        raise ValueError(f"Bilinmeyen kaynak: {source!r}")
    names = [n for n, t in TABLES.items() if source == "valid" or not t["valid_only"]]
    tables, sources, problems = {}, {}, []
    if source == "test":
        test_dir = test_dir or reports / "test"
        missing = [n for n in names if not (test_dir / f"{n}.csv").exists()]
        if missing:
            raise FileNotFoundError(
                f"Test kipi için {len(missing)} tablo eksik ({_rel(test_dir)}): {', '.join(missing)}. "
                "Bu dosyaları final_test.py üretir; doğrulama dosyalarına geri dönülmez.")
    for n in names:
        if source == "valid":
            tab, src = VALID_LOADERS[n](reports)
        else:
            src = [test_dir / f"{n}.csv"]
            tab = pd.read_csv(src[0])
        cols = TABLES[n]["columns"]
        lacking = [c for c in cols if c not in tab.columns]
        if lacking:
            problems.append(f"{n}: eksik sütun {lacking}")
            continue
        tables[n] = tab[cols].reset_index(drop=True)
        sources[n] = src
    if problems:
        raise ValueError("Tablo şeması uyuşmuyor: " + "; ".join(problems))
    return tables, sources


# ---------------------------------------------------------------------------
# Hipotez özeti (iki kipte de düzenli tablolardan hesaplanır)
# ---------------------------------------------------------------------------
def hypotheses(t: dict, source: str) -> pd.DataFrame:
    arms, cmp_, groups = t["t01_model_arms"], t["t04_grade_compare"].set_index("metric"), \
        t["t06_risk_groups"].set_index("group")
    main = arms[arms["is_main"].astype(bool)].iloc[0]
    roc, prof = cmp_.loc["roc_auc"], cmp_.loc["net_profit"]
    h4 = bool(roc["ci_low"] > 0 and prof["ci_low"] > 0 and roc["delong_p_one_sided"] < ALPHA)
    ratio = groups.loc["Yüksek", "observed_default_rate"] / groups.loc["Düşük", "observed_default_rate"]
    cal = t["t02_calibration"]
    dep = cal[cal["deployed"].astype(bool)].iloc[0]
    mon = t["t10_monetary_diffs"].set_index(["comparison", "lgd_basis"])
    rows = [
        {"hypothesis": "H3", "measure": "Ana model ROC-AUC", "value": main["roc_auc"],
         "ci_low": main["roc_auc_ci_low"], "ci_high": main["roc_auc_ci_high"], "target": f">= {H3_TARGET}",
         "met": bool(main["roc_auc"] >= H3_TARGET)},
        {"hypothesis": "H4", "measure": "Model − kurum notu ROC-AUC (aynı red oranı)", "value": roc["diff"],
         "ci_low": roc["ci_low"], "ci_high": roc["ci_high"],
         "target": "ROC-AUC ve net kâr farkı alt ucu > 0 ve DeLong p < 0,05", "met": h4},
        {"hypothesis": "H4", "measure": "Model − kurum notu net kâr ($ / 1.000 $)", "value": prof["diff"],
         "ci_low": prof["ci_low"], "ci_high": prof["ci_high"], "target": "alt uç > 0", "met": h4},
        {"hypothesis": "H5", "measure": "Yüksek / Düşük batık oranı", "value": ratio, "ci_low": np.nan,
         "ci_high": np.nan, "target": f">= {H5_REQUIRED}", "met": bool(ratio >= H5_REQUIRED)},
        {"hypothesis": "H8", "measure": "Model − tümünü kabul net kâr ($ / 1.000 $, varsayılan LGD)",
         "value": mon.loc[("model_minus_accept_all", "assumed"), "diff_per_1000"],
         "ci_low": mon.loc[("model_minus_accept_all", "assumed"), "ci_low"],
         "ci_high": mon.loc[("model_minus_accept_all", "assumed"), "ci_high"], "target": "raporlanır", "met": None},
        {"hypothesis": "Kalibrasyon", "measure": "ECE (dağıtılan kalibratör)", "value": dep["ece"],
         "ci_low": np.nan, "ci_high": np.nan, "target": "raporlanır", "met": None},
        {"hypothesis": "Kalibrasyon", "measure": "Ortalama tahmin − gözlenen oran",
         "value": dep["mean_pred"] - dep["positive_rate"], "ci_low": np.nan, "ci_high": np.nan,
         "target": "raporlanır", "met": None},
    ]
    out = pd.DataFrame(rows)
    out["set"] = MODES[source]["set_label"]
    out["note"] = MODES[source]["note"]
    return out


# ---------------------------------------------------------------------------
# Şekiller (yalnızca düzenli tablolardan)
# ---------------------------------------------------------------------------
def fig_model_arms(t, ctx, path):
    tab = t["t01_model_arms"].sort_values("roc_auc").reset_index(drop=True)
    fig, ax = plt.subplots(figsize=(7.5, 0.7 * len(tab) + 1.8))
    for i, r in tab.iterrows():
        c = S.MODEL if bool(r["is_main"]) else S.NEUTRAL
        ax.plot([r["roc_auc_ci_low"], r["roc_auc_ci_high"]], [i, i], color=c, lw=2, solid_capstyle="round")
        ax.plot(r["roc_auc"], i, "o", color=c, ms=8, mec=S.SURFACE, mew=2)
        ax.annotate(S.num(r["roc_auc"]), (r["roc_auc_ci_high"], i), xytext=(6, 0), textcoords="offset points",
                    va="center", fontsize=8.5, color=S.INK2)
    ax.axvline(H3_TARGET, color=S.INK2, lw=1)
    ax.annotate(f"H3 hedefi {S.num(H3_TARGET, 2)}", (H3_TARGET, len(tab) - 0.5), xytext=(-4, 0),
                textcoords="offset points", ha="right", va="center", fontsize=8.5, color=S.INK2)
    labels = [f"{lab} · ana model" if bool(m) else lab for lab, m in zip(tab["label"], tab["is_main"])]
    ax.set_yticks(range(len(tab)), labels)
    ax.set_ylim(-0.6, len(tab) - 0.3)
    lo = min(tab["roc_auc_ci_low"].min(), H3_TARGET) - 0.01
    ax.set_xlim(lo, max(tab["roc_auc_ci_high"].max(), H3_TARGET) + 0.012)
    ax.xaxis.set_major_formatter(S.AXIS_NUM)
    ax.grid(axis="y", visible=False)
    ax.set_xlabel("ROC-AUC (nokta ve %95 güven aralığı)")
    ax.set_title("Model kolları: ayırt etme gücü ve 0,70 hedefi")
    S.finish(fig, path, ctx["set_label"], "t01_model_arms.csv")


def fig_reliability(t, ctx, path):
    rel, cal = t["t03_reliability"], t["t02_calibration"]
    dep = cal[cal["deployed"].astype(bool)].iloc[0]
    fig, ax = plt.subplots(figsize=(5.6, 5.0))
    top = float(max(rel["mean_pred"].max(), rel["observed"].max())) * 1.08
    ax.plot([0, top], [0, top], color=S.AXIS, lw=1)
    ax.plot(rel["mean_pred"], rel["observed"], "-o", color=S.MODEL, ms=7, mec=S.SURFACE, mew=1.5)
    ax.set_xlim(0, top)
    ax.set_ylim(0, top)
    ax.set_aspect("equal")
    ax.xaxis.set_major_formatter(S.AXIS_PCT)
    ax.yaxis.set_major_formatter(S.AXIS_PCT)
    ax.set_xlabel("Ortalama kalibre tahmin (eşit sayılı 10 kutu)")
    ax.set_ylabel("Gözlenen batık oranı")
    ax.text(0.03, 0.97, f"ECE {S.num(dep['ece'], 4)}\nBrier {S.num(dep['brier'], 4)}\n"
                        f"Ortalama tahmin {S.pct(dep['mean_pred'], 2)} · gözlenen {S.pct(dep['positive_rate'], 2)}",
            transform=ax.transAxes, va="top", fontsize=8.5, color=S.INK2)
    ax.set_title(f"Kalibrasyon: güvenilirlik eğrisi ({dep['variant']})")
    S.finish(fig, path, ctx["set_label"], "t03_reliability.csv, t02_calibration.csv")


def fig_grade_compare(t, ctx, path):
    boot, cmp_ = t["t05_grade_bootstrap"], t["t04_grade_compare"].set_index("metric")
    metrics = [m for m in ("roc_auc", "ks", "net_profit") if m in cmp_.index]
    fig, axes = plt.subplots(1, len(metrics), figsize=(11, 3.6))
    for ax, m in zip(np.atleast_1d(axes), metrics):
        r = cmp_.loc[m]
        ax.hist(boot[m], bins=40, color="#84b9f3", edgecolor=S.SURFACE, linewidth=0.6)
        ax.axvspan(r["ci_low"], r["ci_high"], color=S.MODEL, alpha=0.10, lw=0)
        ax.axvline(r["diff"], color=S.MODEL, lw=2)
        ax.axvline(0, color=S.INK2, lw=1)
        nd = 2 if m == "net_profit" else 4
        ax.set_title(f"{METRIC_LABELS[m]}\n{S.num(r['diff'], nd)} [{S.num(r['ci_low'], nd)}; {S.num(r['ci_high'], nd)}]",
                     fontsize=10)
        ax.xaxis.set_major_formatter(S.AXIS_NUM)
        ax.set_yticks([])
        ax.grid(axis="y", visible=False)
        ax.spines["left"].set_visible(False)
    roc = cmp_.loc["roc_auc"]
    fig.suptitle(f"Model − kurum notu, aynı red oranında ({S.pct(roc['reject_rate'])}); "
                 f"{S.thousands(roc['n_boot'])} eşli yeniden örnekleme · DeLong tek yönlü "
                 f"p = {S.sci(roc['delong_p_one_sided'])}",
                 x=0.01, ha="left", fontsize=10.5, fontweight="bold")
    S.finish(fig, path, ctx["set_label"] + " · çizgi: nokta tahmini, bant: %95 aralık, gri çizgi: sıfır",
             "t05_grade_bootstrap.csv, t04_grade_compare.csv")


def fig_risk_groups(t, ctx, path):
    g = t["t06_risk_groups"].set_index("group").loc[S.RISK_ORDER].reset_index()
    colors = [S.RISK[x] for x in g["group"]]
    fig, (a1, a2) = plt.subplots(1, 2, figsize=(10, 3.8))
    a1.bar(g["group"], g["share"], color=colors, width=0.6)
    for i, v in enumerate(g["share"]):
        a1.annotate(S.pct(v), (i, v), xytext=(0, 3), textcoords="offset points", ha="center", fontsize=8.5,
                    color=S.INK2)
    a1.set_title("Grup payları")
    a2.bar(g["group"], g["observed_default_rate"], color=colors, width=0.6)
    for i, (v, p) in enumerate(zip(g["observed_default_rate"], g["mean_pred"])):
        a2.plot([i - 0.3, i + 0.3], [p, p], color=S.INK, lw=1.5)
        a2.annotate(S.pct(v), (i, max(v, p)), xytext=(0, 3), textcoords="offset points", ha="center",
                    fontsize=8.5, color=S.INK2)
    ratio = g.set_index("group").loc["Yüksek", "observed_default_rate"] / \
        g.set_index("group").loc["Düşük", "observed_default_rate"]
    a2.set_title(f"Gözlenen batık oranı · Yüksek/Düşük = {S.num(ratio, 2)} (H5: ≥ {S.num(H5_REQUIRED, 0)})")
    for ax in (a1, a2):
        ax.yaxis.set_major_formatter(S.AXIS_PCT)
        ax.grid(axis="x", visible=False)
    S.finish(fig, path, ctx["set_label"] + " · siyah çizgi: ortalama kalibre tahmin", "t06_risk_groups.csv")


def fig_quarters(t, ctx, path):
    q = t["t07_quarters"]
    x = np.arange(len(q))
    fig, (a1, a2) = plt.subplots(1, 2, figsize=(10.5, 3.9))
    a1.vlines(x, q["roc_auc_ci_low"], q["roc_auc_ci_high"], color=S.MODEL, lw=2)
    a1.plot(x, q["roc_auc"], "o", color=S.MODEL, ms=8, mec=S.SURFACE, mew=2)
    a1.set_xticks(x, q["quarter"])
    a1.yaxis.set_major_formatter(S.AXIS_NUM)
    a1.grid(axis="x", visible=False)
    a1.set_title("ROC-AUC ve %95 aralık")
    for grp in S.RISK_ORDER:
        a2.plot(x, q[f"default_rate_{grp}"], "-o", color=S.RISK[grp], ms=7, mec=S.SURFACE, mew=1.5)
        a2.annotate(grp, (x[-1], q[f"default_rate_{grp}"].iloc[-1]), xytext=(8, 0), textcoords="offset points",
                    va="center", fontsize=8.5, color=S.INK2)
    a2.set_xticks(x, q["quarter"])
    a2.set_xlim(-0.3, len(q) - 0.4)
    a2.set_ylim(0, None)
    a2.yaxis.set_major_formatter(S.AXIS_PCT)
    a2.grid(axis="x", visible=False)
    a2.set_title("Risk gruplarının gözlenen batık oranı")
    S.finish(fig, path, ctx["quarters_label"] + " · dondurulmuş eşikler", "t07_quarters.csv")


def fig_profit_curve(t, ctx, path):
    pc = t["t08_profit_curve"].sort_values("threshold")
    high = ctx["thresholds"]["high"]          # kâr yalnızca red (yüksek) eşiğine bağlıdır; düşük eşik çizilmez
    no_reject = pc.loc[pc["reject_rate"] == pc["reject_rate"].min(), "net_profit"].iloc[-1]
    pc = pc[pc["threshold"] <= 0.6]
    fig, ax = plt.subplots(figsize=(8, 4.2))
    ax.plot(pc["threshold"], pc["net_profit"], color=S.MODEL, lw=2)
    ax.axhline(no_reject, color=S.NEUTRAL, lw=1)
    ax.annotate(f"red yok (tümünü kabul): {S.num(no_reject, 2)}", (0.6, no_reject), xytext=(0, -4),
                textcoords="offset points", ha="right", va="top", fontsize=8.5, color=S.INK2)
    at_high = pc.iloc[(pc["threshold"] - high).abs().argmin()]
    ax.axvline(high, color=S.INK2, lw=1)
    ax.annotate(f"dondurulmuş red eşiği {S.num(high, 4)}\nnet kâr {S.num(at_high['net_profit'], 2)} · "
                f"red {S.pct(at_high['reject_rate'])}", (high, 0), xytext=(6, 6), textcoords="offset points",
                fontsize=8.5, color=S.INK2, va="bottom")
    ax.set_ylim(0, None)
    ax.set_xlim(0, 0.6)
    ax.xaxis.set_major_formatter(S.AXIS_NUM)
    ax.yaxis.set_major_formatter(S.AXIS_NUM)
    ax.set_xlabel("Red eşiği (kalibre temerrüt olasılığı ≥ eşik → red)")
    ax.set_ylabel("Net kâr ($ / 1.000 $ anapara)")
    ax.set_title("Net kâr eğrisi ve dondurulmuş red eşiği")
    S.finish(fig, path, ctx["set_label"] + f" · LGD {S.num(ctx['lgd'], 4)} (eğitimden, dondurulmuş)",
             "t08_profit_curve.csv, freeze_manifest.json")


def fig_monetary(t, ctx, path):
    pol = t["t09_monetary_policies"].set_index("policy").loc[["accept_all", "model", "grade"]].reset_index()
    diffs = t["t10_monetary_diffs"]
    diffs = diffs[diffs["lgd_basis"] == "assumed"].reset_index(drop=True)
    fig, (a1, a2) = plt.subplots(1, 2, figsize=(10.5, 3.9), gridspec_kw={"width_ratios": [1.1, 1]})
    a1.bar([POLICY_LABELS[p] for p in pol["policy"]], pol["net_profit_assumed_per_1000"],
           color=[POLICY_COLORS[p] for p in pol["policy"]], width=0.6)
    for i, (v, rr) in enumerate(zip(pol["net_profit_assumed_per_1000"], pol["reject_rate"])):
        a1.annotate(f"{S.num(v, 2)} $\nred {S.pct(rr)}", (i, v), xytext=(0, 3), textcoords="offset points",
                    ha="center", fontsize=8.5, color=S.INK2)
    a1.set_ylim(0, pol["net_profit_assumed_per_1000"].max() * 1.2)
    a1.yaxis.set_major_formatter(S.AXIS_NUM)
    a1.grid(axis="x", visible=False)
    a1.set_title("Net kâr ($ / 1.000 $ anapara)")
    names = {"model_minus_accept_all": "Model − tümünü kabul", "model_minus_grade": "Model − kurum notu"}
    for i, r in diffs.iterrows():
        a2.plot([r["ci_low"], r["ci_high"]], [i, i], color=S.MODEL, lw=2, solid_capstyle="round")
        a2.plot(r["diff_per_1000"], i, "o", color=S.MODEL, ms=8, mec=S.SURFACE, mew=2)
        a2.annotate(f"{S.num(r['diff_per_1000'], 2)} [{S.num(r['ci_low'], 2)}; {S.num(r['ci_high'], 2)}]",
                    (r["ci_high"], i), xytext=(6, 0), textcoords="offset points", va="center", fontsize=8.5,
                    color=S.INK2)
    a2.axvline(0, color=S.INK2, lw=1)
    a2.set_yticks(range(len(diffs)), [names[c] for c in diffs["comparison"]])
    a2.set_ylim(-0.6, len(diffs) - 0.4)
    span = max(abs(diffs["ci_low"]).max(), abs(diffs["ci_high"]).max())
    a2.set_xlim(min(-0.5, diffs["ci_low"].min() - 0.3), span * 1.9)
    a2.xaxis.set_major_formatter(S.AXIS_NUM)
    a2.grid(axis="y", visible=False)
    a2.set_title("Fark ve %95 aralık ($ / 1.000 $)")
    S.finish(fig, path, ctx["set_label"] + " · varsayılan LGD; aynı red oranı",
             "t09_monetary_policies.csv, t10_monetary_diffs.csv")


def fig_threshold_sensitivity(t, ctx, path):
    s = t["t11_threshold_sensitivity"].sort_values("lgd").reset_index(drop=True)
    labels = [("%" + S.num(100 * v, 1).rstrip("0").rstrip(",")) + (" *" if f else "")
              for v, f in zip(s["lgd"], s["is_frozen_lgd"])]
    x = np.arange(len(s))
    fig, (a1, a2) = plt.subplots(1, 2, figsize=(10.5, 3.9))
    a1.plot(x, s["best_threshold"], "-o", color=S.MODEL, ms=7, mec=S.SURFACE, mew=1.5)
    a1.axhline(ctx["thresholds"]["high"], color=S.INK2, lw=1)
    a1.annotate(f"dondurulmuş eşik {S.num(ctx['thresholds']['high'], 4)}", (x[-1], ctx["thresholds"]["high"]),
                xytext=(0, 4), textcoords="offset points", ha="right", fontsize=8.5, color=S.INK2)
    a1.set_xticks(x, labels)
    a1.yaxis.set_major_formatter(S.AXIS_NUM)
    a1.grid(axis="x", visible=False)
    a1.set_xlabel("Kayıp oranı (LGD) varsayımı")
    a1.set_title("En kârlı red eşiği (B)")
    w = 0.38
    a2.bar(x - w / 2, s["gap_best_minus_frozen"], w, color=S.MODEL, label="En kârlı − dondurulmuş eşik (B)")
    a2.bar(x + w / 2, s["A_frozen_minus_accept_all"], w, color=S.THIRD,
           label="Dondurulmuş eşik − tümünü kabul (A)")
    a2.axhline(0, color=S.INK2, lw=1)
    a2.set_xticks(x, labels)
    a2.yaxis.set_major_formatter(S.AXIS_NUM)
    a2.grid(axis="x", visible=False)
    a2.set_xlabel("Kayıp oranı (LGD) varsayımı")
    a2.set_title("Net kâr farkı ($ / 1.000 $)")
    a2.legend(fontsize=8.5, loc="upper left")
    S.finish(fig, path, "Doğrulama 2014 · * dondurulmuş LGD", "t11_threshold_sensitivity.csv")


def fig_psi_features(t, ctx, path):
    p = t["t13_psi_features"].sort_values("psi_observed_quarter_max", ascending=True).tail(15)
    names = {"feat_fico_mean": "FICO ortalaması", "feat_credit_age_months": "hesap yaşı (ay)",
             "feat_emp_length_num": "çalışma süresi (yıl)", "feat_loan_to_income": "tutar / gelir",
             "feat_emp_length_missing": "çalışma süresi eksik"}
    fig, ax = plt.subplots(figsize=(8, 5.2))
    ax.barh([names.get(f, f) for f in p["feature"]], p["psi_observed_quarter_max"], color=S.MODEL, height=0.6)
    ax.axvline(0.10, color=S.INK2, lw=1)
    ax.annotate("uyarı sınırı 0,10", (0.10, len(p) - 0.5), xytext=(4, 0), textcoords="offset points",
                fontsize=8.5, color=S.INK2, va="center")
    ax.set_xlim(0, max(0.12, p["psi_observed_quarter_max"].max() * 1.15))
    ax.xaxis.set_major_formatter(S.AXIS_NUM)
    ax.grid(axis="y", visible=False)
    ax.set_xlabel("PSI, gözlenen değerler (eksikler hariç), 2014 çeyreklerinin en yükseği")
    n_miss = int((t["t13_psi_features"]["psi_2014"] >= 0.10).sum())
    ax.set_title("Değişken kayması: en yüksek 15 değişken (referans eğitim)")
    S.finish(fig, path, f"Doğrulama 2014 · eksik kutusu dahil {n_miss} değişken 0,10'u aşıyor "
                        "(neden: eğitimde büro alanlarının eksikliği)", "t13_psi_features.csv")


FIGURES = [  # (dosya adı, fonksiyon, kullandığı tablolar, yalnızca doğrulama)
    ("fig01_model_arms", fig_model_arms, ["t01_model_arms"], False),
    ("fig02_reliability", fig_reliability, ["t03_reliability", "t02_calibration"], False),
    ("fig03_grade_compare", fig_grade_compare, ["t05_grade_bootstrap", "t04_grade_compare"], False),
    ("fig04_risk_groups", fig_risk_groups, ["t06_risk_groups"], False),
    ("fig05_quarters", fig_quarters, ["t07_quarters"], False),
    ("fig06_profit_curve", fig_profit_curve, ["t08_profit_curve"], False),
    ("fig07_monetary", fig_monetary, ["t09_monetary_policies", "t10_monetary_diffs"], False),
    ("fig08_threshold_sensitivity", fig_threshold_sensitivity, ["t11_threshold_sensitivity"], True),
    ("fig09_psi_features", fig_psi_features, ["t13_psi_features"], True),
]


# ---------------------------------------------------------------------------
# Çalıştırma
# ---------------------------------------------------------------------------
def run(source: str, reports: Path = REPORTS, out_root: Path | None = None, test_dir: Path | None = None) -> dict:
    S.apply()
    out = (out_root or reports / "final") / source
    tables, sources = load_tables(source, reports, test_dir)
    frz_path = reports / FREEZE_MANIFEST
    frz = _json(frz_path)
    snap = frz["snapshot"]
    ctx = {**MODES[source], "thresholds": snap["thresholds"], "lgd": snap["lgd"]["assumption"]}

    def src_entries(paths):
        return [{"path": _rel(p), "sha256": sha256(p)} for p in dict.fromkeys(paths)]

    outputs = []
    for name, tab in tables.items():
        f = out / "tables" / f"{name}.csv"
        f.parent.mkdir(parents=True, exist_ok=True)
        tab.to_csv(f, index=False, encoding="utf-8")
        outputs.append({"file": _rel(f), "kind": "table", "sources": src_entries(sources[name])})
    hyp = hypotheses(tables, source)
    f = out / "tables" / f"{HYPOTHESES_TABLE}.csv"
    hyp.to_csv(f, index=False, encoding="utf-8")
    used = ["t01_model_arms", "t02_calibration", "t04_grade_compare", "t06_risk_groups", "t10_monetary_diffs"]
    outputs.append({"file": _rel(f), "kind": "table",
                    "sources": src_entries([p for n in used for p in sources[n]])})

    skipped = []
    for name, fn, needs, valid_only in FIGURES:
        if valid_only and source != "valid":
            skipped.append({"figure": name, "reason": "yalnızca doğrulama (test karşılığı yok)"})
            continue
        f = out / "figures" / f"{name}.png"
        fn(tables, ctx, f)
        paths = [p for n in needs for p in sources[n]] + ([frz_path] if name in (
            "fig06_profit_curve", "fig08_threshold_sensitivity") else [])
        outputs.append({"file": _rel(f), "kind": "figure", "tables": needs, "sources": src_entries(paths)})

    manifest = {
        "task": "T7.5 final şekil ve tabloları", "source": source, "set_label": MODES[source]["set_label"],
        "note": MODES[source]["note"], "created": date.today().isoformat(), "git_commit": git_commit(),
        "dpi": S.DPI, "test_set_opened": bool(frz.get("test_set_opened", False)),
        "frozen": {"manifest": _rel(frz_path), "manifest_sha256": sha256(frz_path),
                   "thresholds": snap["thresholds"], "lgd": snap["lgd"]["assumption"]},
        "table_schemas": {n: TABLES[n]["columns"] for n in tables},
        "outputs": outputs, "skipped": skipped,
    }
    (out / "manifest.json").write_text(json.dumps(manifest, indent=2, ensure_ascii=False), encoding="utf-8")
    return manifest


def main() -> None:
    p = argparse.ArgumentParser(description="KrediLens T7.5 final şekil ve tabloları")
    p.add_argument("--source", choices=sorted(MODES), default="valid")
    a = p.parse_args()
    m = run(a.source)
    n_fig = sum(o["kind"] == "figure" for o in m["outputs"])
    n_tab = sum(o["kind"] == "table" for o in m["outputs"])
    print(f"{n_fig} şekil, {n_tab} tablo -> reports/final/{a.source}/ (atlanan: {len(m['skipped'])})")


if __name__ == "__main__":
    main()
