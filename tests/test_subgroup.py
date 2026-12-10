"""T8.1 alt grup analizi birim testleri (sentetik veriyle; gerçek veri ya da model gerekmez)."""
import numpy as np
import pandas as pd
import pytest

from src.evaluation import subgroup as SG


def test_tercile_bounds_from_given_values_and_rounded():
    v = np.arange(1, 90001, dtype=float)            # 1/3 ≈ 30000,3 ; 2/3 ≈ 60000,7
    b = SG.tercile_bounds(v)
    assert b["raw"] == pytest.approx([np.quantile(v, 1 / 3), np.quantile(v, 2 / 3)])
    assert b["rounded"] == [30000.0, 60000.0]
    assert sum(b["train_shares"]) == pytest.approx(1.0)


def test_tercile_bounds_reject_collapsed_rounding():
    with pytest.raises(ValueError):
        SG.tercile_bounds(np.r_[np.full(100, 10000.0), np.full(100, 10200.0)])


def test_assign_tercile_is_lower_closed():
    labs = SG.tercile_labels([8000.0, 14000.0])
    got = SG.assign_tercile([0, 7999, 8000, 13999, 14000, 1e6], [8000.0, 14000.0])
    assert list(got) == [labs[0], labs[0], labs[1], labs[1], labs[2], labs[2]]
    assert labs[0] == "< 8.000 $" and labs[2] == "≥ 14.000 $"


def test_assign_tercile_rejects_missing():
    with pytest.raises(ValueError):
        SG.assign_tercile([1.0, np.nan], [1.0, 2.0])


def test_purpose_merge_keeps_lending_club_other_separate():
    s = ["debt_consolidation"] * 1500 + ["other"] * 1200 + ["wedding"] * 10 + ["house"] * 999
    lab, merged = SG.purpose_groups(s, min_n=1000)
    assert merged == ["house", "wedding"]
    vc = pd.Series(lab).value_counts()
    assert vc["other"] == 1200 and vc[SG.OTHER_LABEL] == 1009 and vc["debt_consolidation"] == 1500


def test_subgroup_row_calibration_flag_and_h5():
    rng = np.random.default_rng(42)
    n = 6000
    p = rng.uniform(0.02, 0.5, n)
    y = (rng.random(n) < p).astype(int)                 # iyi kalibre
    amount = np.full(n, 10000.0)
    good = SG.subgroup_row(y, p, amount, low=0.1, high=0.3, n_boot=200)
    assert not good["calibration_significant"]
    assert good["default_rate_ci_low"] <= good["default_rate"] <= good["default_rate_ci_high"]
    expected = y[p >= 0.3].mean() / y[p < 0.1].mean()
    assert good["h5_ratio"] == pytest.approx(expected)
    assert good["h5_met"] == (expected >= 3)
    assert good["n_Düşük"] + good["n_Orta"] + good["n_Yüksek"] == n
    bad = SG.subgroup_row(y, np.clip(p + 0.05, 0, 1), amount, low=0.1, high=0.3, n_boot=200)
    assert bad["calibration_significant"] and bad["calibration_gap"] > 0


def test_evaluate_subgroups_covers_every_record():
    rng = np.random.default_rng(42)
    n = 4000
    p = rng.uniform(0.02, 0.5, n)
    bounds = [40000.0, 70000.0]
    df = pd.DataFrame({
        "y": (rng.random(n) < p).astype(int), "p": p, "amount": rng.uniform(1000, 35000, n),
        "purpose": SG.purpose_groups(rng.choice(["a", "b", "c"], n, p=[0.6, 0.38, 0.02]), min_n=1000)[0],
        "annual_inc": SG.assign_tercile(rng.uniform(10000, 150000, n), bounds),
        "loan_amnt": SG.assign_tercile(rng.uniform(1000, 35000, n), [8000.0, 14000.0]),
    })
    df.attrs["tercile_labels"] = {"annual_inc": SG.tercile_labels(bounds),
                                  "loan_amnt": SG.tercile_labels([8000.0, 14000.0])}
    tab = SG.evaluate_subgroups(df, low=0.1, high=0.3, n_boot=50)
    for d in SG.DIMENSIONS:
        assert tab.loc[tab["dimension"] == d, "n"].sum() == n
    pur = tab[tab["dimension"] == "purpose"]["subgroup"].tolist()
    assert pur[-1] == SG.OTHER_LABEL                       # "diğer" en sonda
    inc = tab[tab["dimension"] == "annual_inc"]["subgroup"].tolist()
    assert inc == SG.tercile_labels(bounds)                # dilim sırası korunur
