"""T6.2 parasal etki birim testleri (sentetik veriyle; gerçek veri gerekmez)."""
import numpy as np
import pandas as pd
import pytest

from src.evaluation import monetary as M
from src.evaluation.profit import net_profit


def frame(n=500, seed=42):
    rng = np.random.default_rng(seed)
    p = rng.uniform(0.02, 0.5, n)
    y = (rng.uniform(size=n) < p).astype(int)
    amount = rng.uniform(1000, 30000, n)
    income = np.where(y == 0, amount * rng.uniform(0.05, 0.3, n), 0.0)
    loss_r = np.where(y == 1, amount * rng.uniform(0.2, 0.9, n), 0.0)
    grade = np.array(list("ABCDEFG"))[np.clip((p * 14).astype(int), 0, 6)]
    return pd.DataFrame({"y": y, "p": p, "funded_amnt": amount, "income": income, "loss_realized": loss_r,
                         "grade": grade})


def test_accept_all_has_no_rejection_effects():
    df = frame()
    c = M.policy_components(df["y"], df["income"], df["funded_amnt"], df["loss_realized"], 0.5, np.zeros(len(df)))
    assert c["reject_rate"] == 0 and c["avoided_loss_assumed"] == 0 and c["foregone_income"] == 0
    assert c["per_1000"]["net_profit_assumed"] == pytest.approx(net_profit(df["y"], df["p"], df["income"],
                                                                          df["funded_amnt"], 0.5, 2.0))


def test_identity_gain_equals_avoided_minus_foregone():
    df = frame()
    pol = M.evaluate_policies(df, 0.5, t_high=0.35)
    imp = M.impact(pol)["model_minus_accept_all"]
    for kind in ("assumed", "realized"):
        expected = pol["model"][f"avoided_loss_{kind}"] - pol["model"]["foregone_income"]
        assert imp[f"net_profit_{kind}"] == pytest.approx(expected)


def test_model_policy_matches_profit_definition_and_grade_same_rate():
    df = frame()
    pol = M.evaluate_policies(df, 0.5, t_high=0.35)
    assert pol["model"]["per_1000"]["net_profit_assumed"] == pytest.approx(
        net_profit(df["y"], df["p"], df["income"], df["funded_amnt"], 0.5, 0.35))
    assert pol["grade"]["reject_rate"] == pytest.approx(pol["model"]["reject_rate"])


def test_bootstrap_reproducible_and_consistent():
    df = frame()
    b1 = M.paired_bootstrap_gain(df, 0.5, 0.35, n_boot=25)
    b2 = M.paired_bootstrap_gain(df, 0.5, 0.35, n_boot=25)
    pd.testing.assert_frame_equal(b1, b2)
    s = M.summarize_boot(b1)
    assert set(s) == {"model_minus_accept_all_assumed", "model_minus_accept_all_realized",
                      "model_minus_grade_assumed", "model_minus_grade_realized"}
    assert all(v["ci_low"] <= v["ci_high"] for v in s.values())
