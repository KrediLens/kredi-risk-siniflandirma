"""src/evaluation/metrics.py birim testleri."""
import numpy as np
import pytest
from scipy.stats import ks_2samp
from sklearn.metrics import brier_score_loss, log_loss as sk_log_loss

from src.evaluation.metrics import (
    bootstrap_ci, brier, ece, evaluate, gini, ks_points, ks_statistic, log_loss,
    paired_bootstrap_diff, reliability_table, roc_auc, roc_points,
)


@pytest.fixture
def data():
    rng = np.random.default_rng(42)
    y = rng.integers(0, 2, 5000)
    p = np.clip(0.3 * y + rng.uniform(0, 0.7, 5000), 0, 1)
    return y, p


def test_perfect_separation():
    y = np.array([0, 0, 0, 1, 1, 1])
    p = np.array([0.1, 0.2, 0.3, 0.7, 0.8, 0.9])
    assert roc_auc(y, p) == 1.0 and gini(y, p) == 1.0 and ks_statistic(y, p) == 1.0


def test_random_scores_near_half():
    rng = np.random.default_rng(42)
    y, p = rng.integers(0, 2, 20000), rng.uniform(size=20000)
    assert abs(roc_auc(y, p) - 0.5) < 0.02


def test_ks_matches_scipy(data):
    y, p = data
    assert ks_statistic(y, p) == pytest.approx(ks_2samp(p[y == 1], p[y == 0]).statistic, abs=1e-12)


def test_brier_and_log_loss_match_sklearn(data):
    y, p = data
    assert brier(y, p) == pytest.approx(brier_score_loss(y, p))
    assert log_loss(y, p) == pytest.approx(sk_log_loss(y, np.clip(p, 1e-15, 1 - 1e-15)))


def test_ece_zero_when_calibrated():
    # Her kutuda gözlenen oran tahmine eşit olacak biçimde kurulmuş veri
    p = np.repeat([0.05, 0.25, 0.55, 0.85], 100)
    y = np.concatenate([np.r_[np.ones(int(q * 100)), np.zeros(100 - int(q * 100))] for q in [0.05, 0.25, 0.55, 0.85]])
    assert ece(y, p) == pytest.approx(0.0, abs=1e-12)


def test_ece_detects_miscalibration():
    y = np.r_[np.ones(10), np.zeros(90)]
    p = np.full(100, 0.5)                # gerçek oran 0,10
    assert ece(y, p) == pytest.approx(0.4)


def test_reliability_table_counts(data):
    y, p = data
    t = reliability_table(y, p, n_bins=10)
    assert t["n"].sum() == len(y)
    q = reliability_table(y, p, n_bins=10, strategy="quantile")
    assert q["n"].sum() == len(y) and len(q) == 10


def test_evaluate_keys(data):
    r = evaluate(*data)
    assert {"roc_auc", "gini", "ks", "ks_threshold", "brier", "log_loss", "ece", "n"} <= set(r)


def test_bootstrap_reproducible_and_contains_point(data):
    y, p = data
    m = {"roc_auc": roc_auc, "ks": ks_statistic}
    a = bootstrap_ci(y, p, m, n_boot=200)
    b = bootstrap_ci(y, p, m, n_boot=200)
    assert a == b
    for k in m:
        assert a[k]["ci_low"] <= a[k]["value"] <= a[k]["ci_high"]


def test_paired_diff_of_identical_scores_is_zero(data):
    y, p = data
    r = paired_bootstrap_diff(y, p, p, {"roc_auc": roc_auc}, n_boot=100)["roc_auc"]
    assert r["diff"] == 0 and r["ci_low"] == 0 and r["ci_high"] == 0


def test_paired_diff_detects_better_model(data):
    y, p = data
    rng = np.random.default_rng(0)
    worse = p + rng.normal(0, 0.5, len(p))
    r = paired_bootstrap_diff(y, p, worse, {"roc_auc": roc_auc}, n_boot=200)["roc_auc"]
    assert r["diff"] > 0 and r["ci_low"] > 0 and r["share_diff_le_0"] == 0


def test_curve_helpers(data):
    y, p = data
    roc = roc_points(y, p)
    assert roc["fpr"].iloc[-1] == 1 and roc["tpr"].iloc[-1] == 1
    ks = ks_points(y, p)
    assert ks["cdf_good"].is_monotonic_increasing and ks["cdf_bad"].iloc[-1] == 1
    assert (ks["cdf_good"] - ks["cdf_bad"]).abs().max() == pytest.approx(ks_statistic(y, p), abs=0.02)


def test_input_validation():
    with pytest.raises(ValueError):
        roc_auc([0, 1, 2], [0.1, 0.2, 0.3])
    with pytest.raises(ValueError):
        roc_auc([0, 1], [0.1])
    with pytest.raises(ValueError):
        roc_auc([0, 1], [0.1, np.nan])
