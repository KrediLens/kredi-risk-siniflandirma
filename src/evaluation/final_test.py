"""KrediLens — T8.2 son değerlendirme betiği (docs/test_acilis_plani.md; test açılışında T9.1'de bir kez çalışır).

İki kip:
  --dry-run   Kuru çalıştırma, YALNIZCA doğrulama 2014: H tabloları doğrulama B'de (eşiklerin seçildiği küme,
              test yerine geçmez), çeyrekler 2014'ün dört çeyreğinde. Üretilen sayılar önceki görevlerin ölçüt
              dosyalarıyla karşılaştırılır; tek bir uyuşmazlık betiği durdurur. Çıktı: reports/final_test_dryrun/.
  --open-test Test kümesinin TEK SEFERLİK açılışı. Yalnızca şunların hepsi sağlanırsa çalışır:
              --confirm "TEST KÜMESİNİ AÇ"; `freeze --verify` uyuşuyor; reports/test/test_results.json henüz yok.
              Açılıştan önce test dosyası denetlenir (283.026 kayıt, hepsi 2015, eğitim/doğrulamayla ortak id yok;
              id'ler tam sayı olarak karşılaştırılır). Parasal sütunlar bu adımda ham veriden yalnızca test
              kimlikleri için çıkarılır (T8.2 karar c). Çıktı: reports/test/ (düzenlenmez, yeniden çalıştırılmaz).

Hiçbir şey seçilmez ya da uydurulmaz: model, kalibratör, eşikler, LGD ve protokol model kartından / dondurma
manifestosundan alınır. Hesaplananlar (her biri 1.000 yeniden örnekleme, random_state=42, %95 yüzdelik aralık):
  H2  model kolları (LR 13 girdi, LightGBM 13 girdi, ana model 33 girdi; T8.2 karar a): ROC-AUC, KS + aralık,
      Brier, ECE (kolların girdi sayıları farklıdır; fark yalnızca algoritmadan gelmez)
  H3  ana modelin ROC-AUC'si ve aralığı; nokta değeri ≥ 0,70 → sağlandı
  H4  compare.py protokolü: aynı red oranında model − kurum notu (grade A–G; karar b), eşli örneklem + DeLong
  H5  Yüksek / Düşük gözlenen batık oranı + aralık (dondurulmuş eşikler); ≥ 3 → sağlandı
  H8  monetary.py: tümünü kabul / model / kurum notu; farklar ve aralıklar
  Kalibrasyon (ECE, ortalama tahmin − gözlenen, güvenilirlik tablosu), çeyrek kararlılığı (T7.1 yöntemi) ve
  skor PSI'ı (referans 2014 Ç1, T7.2 kutuları).
Tablolar src/reporting/make_figures.py'nin test kipi sözleşmesine uyar (t01–t10).

Kullanım:
    python -m src.evaluation.final_test --dry-run
    python -m src.evaluation.final_test --open-test --confirm "TEST KÜMESİNİ AÇ"     # yalnızca açılış oturumunda
"""
from __future__ import annotations

import argparse
import json
import time
from datetime import datetime
from pathlib import Path

import joblib
import numpy as np
import pandas as pd

from src.data.eval_columns import DEFAULT_RAW, MONETARY_COLS, check_not_model_inputs, extract
from src.data.leakage import BENCHMARK_COL, DATE_COL, ID_COL, assert_no_leakage
from src.evaluation import psi as PSI
from src.evaluation.compare import (
    decide, delong_test, frozen_lgd, paired_bootstrap, point_comparison, summarize,
)
from src.evaluation.freeze import H2_ARMS, MANIFEST, sha256_bytes, verify
from src.evaluation.grade_benchmark import encode_grade, load_grade_benchmark
from src.evaluation.metrics import bootstrap_ci, evaluate, ks_statistic, reliability_table, roc_auc
from src.evaluation.monetary import evaluate_policies, impact, paired_bootstrap_gain, summarize_boot
from src.evaluation.profit import (
    attach, good_income, group_table, load_model, load_monetary, profit_curve, realized_loss, threshold_grid,
)
from src.evaluation.stability import assign_quarter, evaluate_quarters
from src.models.calibrate import MODEL_CARD_JSON
from src.models.preprocessing import PROJECT_ROOT, load_split, split_valid_ab

RANDOM_STATE = 42
ALPHA = 0.05
N_BOOT = 1000
H3_TARGET, H5_REQUIRED = 0.70, 3.0
CONFIRM_TEXT = "TEST KÜMESİNİ AÇ"
TEST_FILE = PROJECT_ROOT / "data" / "locked" / "test_2015.parquet"
TEST_N, TEST_YEAR = 283_026, 2015
GRADE_FILE = PROJECT_ROOT / "data" / "benchmark" / "grade_benchmark.parquet"
MONETARY_TEST = PROJECT_ROOT / "data" / "benchmark" / "monetary_test.parquet"
REPORTS = PROJECT_ROOT / "reports"
OUT_DRY, OUT_TEST = REPORTS / "final_test_dryrun", REPORTS / "test"
ARM_LABELS = {"lr": "Lojistik regresyon (13 girdi)", "lgbm_unweighted": "LightGBM (13 girdi)",
              "main": "LightGBM + 20 büro alanı"}
TOL = 1e-9


# ---------------------------------------------------------------------------
# Dondurulmuş öğeler
# ---------------------------------------------------------------------------
def load_frozen(card_path: Path, require_arms: bool) -> dict:
    model, card, sha = load_model(card_path)                       # SHA kartla denetlenir
    th = card["thresholds"]
    man = json.loads(MANIFEST.read_text(encoding="utf-8"))
    frozen_arms = man["snapshot"].get("h2_arms")
    if frozen_arms is None and require_arms:
        raise RuntimeError("Manifestoda H2 kolları yok; önce `freeze --refreeze` (T8.2).")
    arms = {}
    for name, rel in H2_ARMS.items():
        path = PROJECT_ROOT / rel
        got = sha256_bytes(path)
        if frozen_arms is not None and frozen_arms[name]["sha256"] != got:
            raise RuntimeError(f"H2 kolu {name} SHA-256 manifestoyla uyuşmuyor")
        arm = joblib.load(path)
        # issue_d yalnızca hesap yaşı için okunur (model girdisi değil); sızıntı denetimi dışında tutulur
        cols = arm.named_steps["pre"].named_steps["derive"].required_columns()
        assert_no_leakage(c for c in cols if c != DATE_COL)
        arms[name] = arm
    return {"model": model, "card": card, "sha": sha, "low": float(th["low"]), "high": float(th["high"]),
            "arms": arms, "arms_frozen": frozen_arms is not None, "manifest": man}


# ---------------------------------------------------------------------------
# Veri
# ---------------------------------------------------------------------------
def _as_int_ids(s) -> np.ndarray:
    return pd.to_numeric(pd.Series(s), errors="raise").astype("int64").to_numpy()


def check_test_frame(X: pd.DataFrame, train_ids, valid_ids, n_expected: int = TEST_N,
                     year: int = TEST_YEAR) -> dict:
    """Açılış öncesi denetimler (plan, T9.1). Herhangi biri sağlanmazsa durur."""
    years = pd.to_datetime(X[DATE_COL]).dt.year
    ids = _as_int_ids(X[ID_COL])
    overlap = int(len(np.intersect1d(ids, np.concatenate([_as_int_ids(train_ids), _as_int_ids(valid_ids)]))))
    out = {"n": int(len(X)), "n_expected": n_expected, "all_year": bool((years == year).all()),
           "duplicate_ids": int(pd.Series(ids).duplicated().sum()), "id_overlap_train_valid": overlap}
    ok = out["n"] == n_expected and out["all_year"] and out["duplicate_ids"] == 0 and overlap == 0
    if not ok:
        raise RuntimeError(f"Test dosyası denetimi başarısız: {out}")
    return out


def _frame(model, X: pd.DataFrame, y, mon: pd.DataFrame, bench: pd.DataFrame) -> pd.DataFrame:
    """compare.scored_validation ile aynı sıra: önce tahmin (yalnızca model sütunları), sonra id ile birleştirme."""
    df = pd.DataFrame({ID_COL: X[ID_COL].astype(str).to_numpy(), "y": np.asarray(y).astype(int),
                       "p": model.predict_proba(X)[:, 1],
                       "loan_amnt": pd.to_numeric(X["loan_amnt"], errors="coerce").to_numpy(float)})
    df = attach(attach(df, mon.assign(**{ID_COL: mon[ID_COL].astype(str)}), "parasal tutar"),
                bench.assign(**{ID_COL: bench[ID_COL].astype(str)})[[ID_COL, BENCHMARK_COL]], "kurum notu")
    df["income"] = good_income(df["funded_amnt"], df["total_pymnt"])
    df["loss_realized"] = realized_loss(df["funded_amnt"], df["total_rec_prncp"], df["recoveries"],
                                        df["collection_recovery_fee"])
    return df


def dryrun_data(model) -> dict:
    X_va, y_va = load_split("valid")
    _, _, X_b, y_b = split_valid_ab(X_va, y_va)
    eval_df = _frame(model, X_b, y_b, load_monetary("valid"), load_grade_benchmark("valid"))
    q = assign_quarter(X_va[DATE_COL], year=2014)
    return {"X_eval": X_b, "eval": eval_df, "X_quarters": X_va, "y_quarters": y_va.to_numpy().astype(int),
            "quarters": q, "psi_reference_in_data": True, "label": "Doğrulama B (Tem–Ara 2014)",
            "quarters_label": "Doğrulama 2014 çeyrekleri", "checks": {}}


def test_data(model, raw: Path) -> dict:                          # pragma: no cover - yalnızca açılışta
    """YALNIZCA --open-test yolunda çağrılır: kilitli test dosyasını, 2015 kurum notunu ve parasal sütunları okur."""
    X_tr, _ = load_split("train")
    X_va, _ = load_split("valid")
    df = pd.read_parquet(TEST_FILE)
    y = df.pop("target")
    checks = check_test_frame(df, X_tr[ID_COL], X_va[ID_COL])
    del X_tr, X_va
    g = pd.read_parquet(GRADE_FILE)
    g = g[pd.to_datetime(g[DATE_COL]).dt.year == TEST_YEAR][[ID_COL, BENCHMARK_COL]]
    if not MONETARY_TEST.exists():
        check_not_model_inputs()
        ids = set(df[ID_COL].astype(str))
        mon = extract(raw, {"test": ids})["test"]
        if mon[ID_COL].duplicated().any() or len(ids - set(mon[ID_COL])):
            raise RuntimeError("Test parasal sütunları eksik ya da yinelenen id içeriyor")
        mon.to_parquet(MONETARY_TEST, index=False)
    mon = pd.read_parquet(MONETARY_TEST)
    checks["monetary_test_file"] = str(MONETARY_TEST.relative_to(PROJECT_ROOT))
    return {"X_eval": df, "eval": _frame(model, df, y, mon, g), "X_quarters": df,
            "y_quarters": y.to_numpy().astype(int), "quarters": assign_quarter(df[DATE_COL], year=TEST_YEAR),
            "psi_reference_in_data": False, "label": "Test 2015", "quarters_label": "Test 2015 çeyrekleri",
            "checks": checks}


# ---------------------------------------------------------------------------
# Hesaplar (iki kipte aynı)
# ---------------------------------------------------------------------------
def arms_table(fz: dict, X: pd.DataFrame, y) -> pd.DataFrame:
    two = {"roc_auc": roc_auc, "ks": ks_statistic}
    preds = {**{k: m.predict_proba(X)[:, 1] for k, m in fz["arms"].items()}, "main": fz["model"].predict_proba(X)[:, 1]}
    rows = []
    for k, p in preds.items():
        ci = bootstrap_ci(y, p, two, n_boot=N_BOOT, alpha=ALPHA, random_state=RANDOM_STATE)
        ev = evaluate(y, p)
        rows.append({"model": k, "label": ARM_LABELS[k], "is_main": k == "main", "n": ev["n"],
                     "roc_auc": ci["roc_auc"]["value"], "roc_auc_ci_low": ci["roc_auc"]["ci_low"],
                     "roc_auc_ci_high": ci["roc_auc"]["ci_high"], "ks": ci["ks"]["value"],
                     "ks_ci_low": ci["ks"]["ci_low"], "ks_ci_high": ci["ks"]["ci_high"],
                     "brier": ev["brier"], "ece": ev["ece"], "calibrated": k == "main"})
    return pd.DataFrame(rows)


def h5_ratio_fn(low: float, high: float):
    def f(y, p):
        lo, hi = y[p < low], y[p >= high]
        return float(hi.mean() / lo.mean()) if len(lo) and len(hi) and lo.mean() > 0 else np.nan
    return f


def high_recall_fn(high: float):
    def f(y, p):
        bad = y == 1
        return float((p[bad] >= high).mean()) if bad.any() else np.nan
    return f


def compute(fz: dict, d: dict) -> dict:
    E, low, high = d["eval"], fz["low"], fz["high"]
    y, p = E["y"].to_numpy(), E["p"].to_numpy()
    lgd = fz["lgd"]
    t = {}
    t["t01_model_arms"] = arms_table(fz, d["X_eval"], y)

    ev = evaluate(y, p)
    t["t02_calibration"] = pd.DataFrame([{"variant": fz["card"].get("calibration", {}).get("method", "platt"),
                                          "deployed": True, **{k: ev[k] for k in ("n", "positive_rate", "mean_pred",
                                                                                   "roc_auc", "brier", "log_loss",
                                                                                   "ece")}}])
    t["t03_reliability"] = reliability_table(y, p, 10, "quantile")

    args = (E["y"], E["p"], E[BENCHMARK_COL], E["income"], E["funded_amnt"], lgd, high)
    point = point_comparison(*args)
    boot = paired_bootstrap(*args, n_boot=N_BOOT, random_state=RANDOM_STATE)
    summ = summarize(point, boot)
    dl = delong_test(E["y"], E["p"], encode_grade(E[BENCHMARK_COL]))
    t["t04_grade_compare"] = pd.DataFrame([
        {"metric": m, **summ[m], "reject_rate": point["reject_rate"],
         "delong_ci_low": dl["ci_low"] if m == "roc_auc" else np.nan,
         "delong_ci_high": dl["ci_high"] if m == "roc_auc" else np.nan,
         "delong_p_one_sided": dl["p_one_sided_greater"] if m == "roc_auc" else np.nan} for m in summ])
    t["t05_grade_bootstrap"] = boot

    t["t06_risk_groups"] = group_table(y, p, E["loan_amnt"], low, high)
    h5 = bootstrap_ci(y, p, {"h5": h5_ratio_fn(low, high)}, n_boot=N_BOOT, alpha=ALPHA,
                      random_state=RANDOM_STATE)["h5"]
    # Plan Bölüm 4: Yüksek grup duyarlılığı = batıkların Yüksek gruba düşen payı (raporlanır, karara girmez)
    rec = bootstrap_ci(y, p, {"high_recall": high_recall_fn(high)}, n_boot=N_BOOT, alpha=ALPHA,
                       random_state=RANDOM_STATE)["high_recall"]

    # Çeyrekler (T7.1 yöntemi) + skor PSI'ı (referans 2014 Ç1, T7.2 kutuları)
    pq = fz["model"].predict_proba(d["X_quarters"])[:, 1]
    qdf = pd.DataFrame({"quarter": d["quarters"], "y": d["y_quarters"], "p": pq,
                        "amount": pd.to_numeric(d["X_quarters"]["loan_amnt"], errors="coerce").to_numpy(float)})
    qt, _ = evaluate_quarters(qdf, low, high, n_boot=N_BOOT, random_state=RANDOM_STATE)
    qt = qt.drop(columns=["valid_part"])
    ref, binning = psi_reference(fz["model"])
    qt["score_psi"] = [np.nan if (d["psi_reference_in_data"] and q == PSI.SCORE_REF)
                       else PSI.psi_table(ref, qdf.loc[qdf["quarter"] == q, "p"], binning)[0] for q in qt["quarter"]]
    t["t07_quarters"] = qt

    curve = profit_curve(y, p, E["income"], E["funded_amnt"], lgd, threshold_grid(p), realized=E["loss_realized"])
    t["t08_profit_curve"] = curve

    pol = evaluate_policies(E, lgd, high)
    imp = impact(pol)
    mboot = summarize_boot(paired_bootstrap_gain(E, lgd, high, n_boot=N_BOOT, random_state=RANDOM_STATE))
    t["t09_monetary_policies"] = pd.DataFrame([
        {"policy": k, **{kk: vv for kk, vv in v.items() if kk != "per_1000"},
         **{f"{kk}_per_1000": vv for kk, vv in v["per_1000"].items()}} for k, v in pol.items()])
    t["t10_monetary_diffs"] = pd.DataFrame([
        {"comparison": c, "lgd_basis": b, "diff_per_1000": imp[c][f"net_profit_{b}_per_1000"],
         **{k: mboot[f"{c}_{b}"][k] for k in ("ci_low", "ci_high", "share_le_0")}}
        for c in ("model_minus_accept_all", "model_minus_grade") for b in ("assumed", "realized")])

    grp = t["t06_risk_groups"].set_index("group")
    main = t["t01_model_arms"].set_index("model").loc["main"]
    decision = decide(summ, dl)
    hyp = {
        "H2": {"arms": t["t01_model_arms"][["model", "label", "roc_auc", "roc_auc_ci_low", "roc_auc_ci_high"]]
               .to_dict("records"), "note": "Kolların girdi sayıları farklı (13 / 13 / 33)."},
        "H3": {"roc_auc": main["roc_auc"], "ci": [main["roc_auc_ci_low"], main["roc_auc_ci_high"]],
               "target": H3_TARGET, "met": bool(main["roc_auc"] >= H3_TARGET)},
        "H4": {"decision": decision, "supported": decision["h4_supported"], "delong": dl,
               "reject_rate": point["reject_rate"]},
        "H5": {"ratio": float(grp.loc["Yüksek", "observed_default_rate"] / grp.loc["Düşük", "observed_default_rate"]),
               "ci": [h5["ci_low"], h5["ci_high"]], "required": H5_REQUIRED,
               "met": bool(h5["value"] >= H5_REQUIRED)},
        "H8": {"model_minus_accept_all_assumed_per_1000": imp["model_minus_accept_all"][
            "net_profit_assumed_per_1000"], "model_minus_grade_assumed_per_1000": imp["model_minus_grade"][
            "net_profit_assumed_per_1000"], "bootstrap": mboot},
        "calibration": {"ece": ev["ece"], "mean_pred_minus_observed": ev["mean_pred"] - ev["positive_rate"]},
        "reported_metrics": {"ks": main["ks"], "ks_ci": [main["ks_ci_low"], main["ks_ci_high"]],
                             "brier": main["brier"], "ece": main["ece"],
                             "high_recall": rec["value"], "high_recall_ci": [rec["ci_low"], rec["ci_high"]],
                             "note": "Yüksek grup duyarlılığı = batıkların p ≥ yüksek eşik olan payı; karara girmez."},
    }
    return {"tables": t, "hypotheses": hyp, "n_eval": int(len(E)), "n_quarters": int(len(qdf))}


def psi_reference(model) -> tuple[np.ndarray, dict]:
    """2014 Ç1 skorları ve T7.2 kutuları (dondurulmuş model + dondurulmuş doğrulama verisinden yeniden üretilir)."""
    X_va, _ = load_split("valid")
    q = assign_quarter(X_va[DATE_COL], year=2014)
    ref = model.predict_proba(X_va[q == PSI.SCORE_REF])[:, 1]
    binning = PSI.fit_bins(ref)
    stored = REPORTS / "psi_metrics.json"
    if stored.exists():
        saved = json.loads(stored.read_text(encoding="utf-8")).get("score_reference_binning")
        if saved is not None and not np.allclose(saved["edges"], binning["edges"], rtol=0, atol=1e-12):
            raise RuntimeError("Skor PSI kutuları T7.2'de kaydedilenlerle uyuşmuyor")
    return ref, binning


# ---------------------------------------------------------------------------
# Kuru çalıştırma: önceki ölçüt dosyalarıyla karşılaştırma
# ---------------------------------------------------------------------------
def _max_abs(a, b) -> float:
    a, b = np.asarray(a, float), np.asarray(b, float)
    both_nan = np.isnan(a) & np.isnan(b)
    return float(np.nanmax(np.where(both_nan, 0.0, np.abs(a - b)))) if a.size else 0.0


def dryrun_checks(t: dict, reports: Path = REPORTS, hyp: dict | None = None) -> dict:
    """Kuru çalıştırmanın sayıları önceki görevlerin dosyalarıyla uyuşmalı (T8.2)."""
    js = lambda n: json.loads((reports / n).read_text(encoding="utf-8"))
    csv = lambda n: pd.read_csv(reports / "tables" / n)
    out = {}
    bm = js("bureau_metrics.json")["valid_B_bootstrap_ci"]
    arms = t["t01_model_arms"].set_index("model")
    src = {"lr": "lr", "lgbm_unweighted": "lgbm_unweighted", "main": "lgbm_bureau20"}
    out["H2_arms_vs_bureau_metrics"] = max(
        _max_abs([arms.loc[k, f"{m}{s}"] for m in ("roc_auc", "ks") for s in ("", "_ci_low", "_ci_high")],
                 [bm[v][m][f] for m in ("roc_auc", "ks") for f in ("value", "ci_low", "ci_high")])
        for k, v in src.items())
    cal = csv("calibration_comparison.csv").query("set == 'valid_B' and variant == 'platt'").iloc[0]
    c2 = t["t02_calibration"].iloc[0]
    out["calibration_vs_T4.3"] = _max_abs([c2[k] for k in ("roc_auc", "brier", "log_loss", "ece", "mean_pred")],
                                          [cal[k] for k in ("roc_auc", "brier", "log_loss", "ece", "mean_pred")])
    rel = csv("reliability_B.csv").query("variant == 'platt'")
    out["reliability_vs_T4.3"] = _max_abs(t["t03_reliability"][["mean_pred", "observed", "n"]],
                                          rel[["mean_pred", "observed", "n"]])
    cm = js("compare_metrics.json")["results"]["valid_B"]
    g4 = t["t04_grade_compare"].set_index("metric")
    out["H4_vs_T6.1"] = _max_abs(
        [g4.loc[m, k] for m in ("roc_auc", "ks", "net_profit") for k in ("diff", "ci_low", "ci_high")]
        + [g4.loc["roc_auc", "delong_p_one_sided"]],
        [cm["paired_bootstrap"][m][k] for m in ("roc_auc", "ks", "net_profit") for k in ("diff", "ci_low", "ci_high")]
        + [cm["delong_roc_auc"]["p_one_sided_greater"]])
    out["H4_bootstrap_vs_T6.1"] = _max_abs(t["t05_grade_bootstrap"], csv("compare_bootstrap_B.csv"))
    rg = csv("risk_groups.csv").query("set == 'valid_B'")
    cols = ["n", "share", "observed_default_rate", "mean_pred", "principal_share"]
    out["H5_groups_vs_T5.3"] = _max_abs(t["t06_risk_groups"][cols], rg[cols])
    if hyp is not None:
        # Yüksek grup duyarlılığı önceki dosyalarda yok; T5.3 grup tablosundan türetilerek denetlenir
        bad = rg["n"] * rg["observed_default_rate"]
        out["high_recall_vs_T5.3_groups"] = _max_abs(
            [hyp["reported_metrics"]["high_recall"]], [float(bad[rg["group"] == "Yüksek"].sum() / bad.sum())])
    sq = csv("stability_quarters.csv")
    qcols = ["n", "default_rate", "mean_pred", "roc_auc", "roc_auc_ci_low", "roc_auc_ci_high", "ks", "ece",
             "default_rate_Düşük", "default_rate_Orta", "default_rate_Yüksek"]
    out["quarters_vs_T7.1"] = _max_abs(t["t07_quarters"][qcols], sq[qcols])
    ps = csv("psi_score.csv").set_index("current")["psi"]
    out["score_psi_vs_T7.2"] = _max_abs(t["t07_quarters"].set_index("quarter").loc[ps.index, "score_psi"], ps)
    pc = csv("profit_curve_B.csv")
    out["profit_curve_vs_T5.3"] = _max_abs(t["t08_profit_curve"][["threshold", "net_profit", "net_profit_realized"]],
                                           pc[["threshold", "net_profit", "net_profit_realized"]])
    mp = csv("monetary_policies.csv").query("set == 'valid_B'").set_index("policy")
    t9 = t["t09_monetary_policies"].set_index("policy")
    mcols = ["net_profit_assumed_per_1000", "net_profit_realized_per_1000", "reject_rate"]
    out["H8_policies_vs_T6.2"] = _max_abs(t9.loc[mp.index, mcols], mp[mcols])
    mm = js("monetary_metrics.json")["results"]["valid_B"]["bootstrap_per_1000"]
    t10 = t["t10_monetary_diffs"]
    out["H8_diffs_vs_T6.2"] = _max_abs(t10[["ci_low", "ci_high"]].to_numpy().ravel(),
                                       [mm[f"{c}_{b}"][k] for c, b in zip(t10["comparison"], t10["lgd_basis"])
                                        for k in ("ci_low", "ci_high")])
    return {"max_abs_diff": out, "tolerance": TOL, "all_match": bool(max(out.values()) <= TOL)}


# ---------------------------------------------------------------------------
# Çalıştırma
# ---------------------------------------------------------------------------
def guard_open_test(confirm: str | None, out_dir: Path, problems: list[str]) -> None:
    """Açılış kilidi: onay metni, dondurma denetimi ve tek çalıştırma kuralı."""
    if confirm != CONFIRM_TEXT:
        raise PermissionError(f'Test kümesi yalnızca --confirm "{CONFIRM_TEXT}" ile açılır.')
    if problems:
        raise PermissionError("freeze --verify uyuşmuyor; açılış yapılamaz: " + "; ".join(problems))
    if (out_dir / "test_results.json").exists():
        raise PermissionError(f"{out_dir / 'test_results.json'} zaten var: test yalnızca bir kez çalıştırılır.")


def write_outputs(res: dict, out_dir: Path, meta: dict, results_name: str) -> None:
    out_dir.mkdir(parents=True, exist_ok=True)
    for name, tab in res["tables"].items():
        tab.to_csv(out_dir / f"{name}.csv", index=False, encoding="utf-8")
    doc = {**meta, "hypotheses": res["hypotheses"], "n_eval": res["n_eval"], "n_quarters": res["n_quarters"],
           "tables": sorted(f"{n}.csv" for n in res["tables"])}
    (out_dir / results_name).write_text(json.dumps(doc, indent=2, ensure_ascii=False, default=float),
                                        encoding="utf-8")


def run(mode: str, card_path: Path = MODEL_CARD_JSON, confirm: str | None = None, raw: Path = DEFAULT_RAW) -> dict:
    t0 = time.time()
    problems = verify(card_path, MANIFEST, PROJECT_ROOT)
    if mode == "test":
        guard_open_test(confirm, OUT_TEST, problems)
        OUT_TEST.mkdir(parents=True, exist_ok=True)
        (OUT_TEST / "verify_log.txt").write_text(
            f"{datetime.now().astimezone().isoformat(timespec='seconds')} freeze --verify: uyuşuyor\n",
            encoding="utf-8")
    fz = load_frozen(card_path, require_arms=(mode == "test"))
    fz["lgd"], lgd_check = frozen_lgd(fz["card"])
    d = test_data(fz["model"], raw) if mode == "test" else dryrun_data(fz["model"])
    res = compute(fz, d)
    meta = {
        "task": "T8.2 son değerlendirme" + (" — TEST AÇILIŞI (T9.1)" if mode == "test" else " — kuru çalıştırma"),
        "mode": mode, "evaluation_set": d["label"], "quarters_set": d["quarters_label"],
        "run_at": datetime.now().astimezone().isoformat(timespec="seconds"),
        "model": {"version": fz["card"]["model_version"], "sha256": fz["sha"]},
        "h2_arms_frozen": fz["arms_frozen"],
        "frozen": {"thresholds": {"low": fz["low"], "high": fz["high"]}, "lgd": lgd_check,
                   "manifest_sha256": (fz["card"].get("frozen") or {}).get("manifest_sha256")},
        "freeze_verify": {"matches": not problems, "problems": problems},
        "data_checks": d["checks"], "protocol": {"n_boot": N_BOOT, "random_state": RANDOM_STATE, "alpha": ALPHA,
                                                 "h3_target": H3_TARGET, "h5_required": H5_REQUIRED},
        "test_set_opened": mode == "test",
    }
    if mode == "dry-run":
        meta["consistency_with_previous_tasks"] = dryrun_checks(res["tables"], hyp=res["hypotheses"])
        if not meta["consistency_with_previous_tasks"]["all_match"]:
            write_outputs(res, OUT_DRY, meta, "dryrun_results.json")
            raise RuntimeError(f"Kuru çalıştırma önceki ölçütlerle uyuşmuyor: "
                               f"{meta['consistency_with_previous_tasks']['max_abs_diff']}")
    meta["seconds"] = round(time.time() - t0, 1)
    write_outputs(res, OUT_TEST if mode == "test" else OUT_DRY, meta,
                  "test_results.json" if mode == "test" else "dryrun_results.json")
    return {"meta": meta, **res}


def main() -> None:
    ap = argparse.ArgumentParser(description="KrediLens T8.2 son değerlendirme")
    g = ap.add_mutually_exclusive_group(required=True)
    g.add_argument("--dry-run", action="store_true", help="Yalnızca doğrulama 2014 (önceki ölçütlerle denetim)")
    g.add_argument("--open-test", action="store_true", help="Test kümesinin tek seferlik açılışı")
    ap.add_argument("--confirm", default=None, help=f'Açılış için tam olarak "{CONFIRM_TEXT}"')
    ap.add_argument("--card", type=Path, default=MODEL_CARD_JSON)
    ap.add_argument("--raw", type=Path, default=DEFAULT_RAW)
    a = ap.parse_args()
    out = run("test" if a.open_test else "dry-run", a.card, a.confirm, a.raw)
    h = out["hypotheses"]
    print(f"{out['meta']['evaluation_set']}: H3 ROC-AUC {h['H3']['roc_auc']:.4f} · H4 {h['H4']['supported']} · "
          f"H5 {h['H5']['ratio']:.2f} · {out['meta']['seconds']} sn")
    if a.dry_run:
        c = out["meta"]["consistency_with_previous_tasks"]
        print(f"önceki görevlerle uyum: {c['all_match']} (en büyük fark {max(c['max_abs_diff'].values()):.2e})")


if __name__ == "__main__":
    main()
