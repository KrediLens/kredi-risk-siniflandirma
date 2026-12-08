"""T7.3 eşik duyarlılığı birim testleri (sentetik veriyle; gerçek veri gerekmez)."""
import numpy as np
import pandas as pd
import pytest

from src.evaluation import sensitivity as S
from src.evaluation.profit import profit_curve, select_high, select_low, threshold_grid


def synthetic(n=3000, seed=42):
    rng = np.random.default_rng(seed)
    z = rng.normal(size=n)
    y = (rng.uniform(size=n) < 1 / (1 + np.exp(-(-1.8 + 1.2 * z)))).astype(int)
    p = np.round(1 / (1 + np.exp(-(-1.8 + 1.0 * z + rng.normal(scale=0.5, size=n)))), 6)
    amount = rng.uniform(1000, 20000, n)
    income = np.where(y == 0, amount * rng.uniform(0.05, 0.3, n), 0.0)
    return pd.DataFrame({"y": y, "p": p, "funded_amnt": amount, "income": income})


def test_best_threshold_non_increasing_in_lgd_and_gap_non_negative():
    B, A = synthetic(), synthetic(seed=7)
    tab, curves = S.lgd_sensitivity(B, A, [0.4, 0.5, 0.6, 0.7], t_frozen=0.25)
    assert list(tab["lgd"]) == [0.4, 0.5, 0.6, 0.7]
    # kayıp oranı arttıkça red cazipleşir: en kârlı eşik küçülür ya da aynı kalır
    assert (np.diff(tab["best_threshold"]) <= 1e-12).all()
    assert (tab["gap_best_minus_frozen"] >= -1e-12).all()
    assert (tab["best_minus_accept_all"] >= -1e-12).all()
    assert set(curves) == {0.4, 0.5, 0.6, 0.7}


def test_matches_select_high_at_given_lgd():
    B = synthetic()
    grid = threshold_grid(B["p"])
    lgd = 0.52
    curve = profit_curve(B["y"], B["p"], B["income"], B["funded_amnt"], lgd, grid)
    t_star = select_high(curve)
    row, _ = S.lgd_row(B["y"], B["p"], B["income"], B["funded_amnt"], lgd, t_star, grid)
    assert row["best_threshold"] == t_star
    assert row["gap_best_minus_frozen"] == pytest.approx(0.0)
    assert row["frozen_in_near_optimal"]


def test_frozen_threshold_added_to_grid():
    B, A = synthetic(), synthetic(seed=7)
    tab, _ = S.lgd_sensitivity(B, A, [0.5], t_frozen=0.123456)     # ızgarada olmayan eşik
    assert tab["frozen_threshold"].iloc[0] == 0.123456
    assert np.isfinite(tab["A_frozen_net_profit"].iloc[0])


def test_low_rule_quarters():
    df = synthetic(4000)
    df["quarter"] = np.repeat(["Ç1", "Ç2", "Ç3", "Ç4"], 1000)
    t_low, t_high = 0.10, 0.30
    low = S.low_rule_quarters(df, t_low, t_high, n_boot=100, max_rate=0.07)
    assert list(low["quarter"]) == ["Ç1", "Ç2", "Ç3", "Ç4"]
    for _, r in low.iterrows():
        part = df[df["quarter"] == r["quarter"]]
        m = part["p"] < t_low
        assert r["low_default_rate"] == pytest.approx(part.loc[m, "y"].mean())
        assert r["low_default_rate_ci_low"] <= r["low_default_rate"] <= r["low_default_rate_ci_high"]
        assert r["rule_met"] == (r["low_default_rate"] < 0.07)
        expected = select_low(part["y"], part["p"], t_high, threshold_grid(part["p"]), 0.07)
        assert r["low_threshold_if_selected_here"] == expected


def test_low_rule_requires_all_quarters():
    df = synthetic(300)
    df["quarter"] = "Ç1"
    with pytest.raises(ValueError):
        S.low_rule_quarters(df, 0.1, 0.3, n_boot=10)
