"""T7.4 girdi sınırları birim testleri (sentetik veriyle; gerçek veri gerekmez)."""
import numpy as np
import pandas as pd
import pytest

from src.data import input_ranges as IR
from src.data.leakage import BASE_FEATURE_COLS, BUREAU_FEATURE_COLS, DATE_COL


def _raw_frame(n: int = 3000, seed: int = 42) -> pd.DataFrame:
    """load_split çıktısına benzeyen ham çerçeve (13 temel + 20 büro sütunu + issue_d)."""
    rng = np.random.default_rng(seed)
    fico_low = rng.choice(np.arange(660, 850, 5), size=n).astype(float)
    df = pd.DataFrame({
        "loan_amnt": rng.uniform(1000, 35000, n).round(-2),
        "annual_inc": rng.lognormal(11, 0.5, n),
        "dti": rng.uniform(0, 35, n),
        "emp_length": rng.choice(["< 1 year", "1 year", "5 years", "10+ years", None], size=n),
        "home_ownership": rng.choice(["RENT", "MORTGAGE", "OWN", "NONE"], size=n, p=[0.45, 0.45, 0.099, 0.001]),
        "purpose": rng.choice(["debt_consolidation", "credit_card", "renewable_energy"], size=n,
                              p=[0.6, 0.39, 0.01]),
        "fico_range_low": fico_low,
        "fico_range_high": fico_low + 4,
        "open_acc": rng.poisson(10, n).astype(float),
        "delinq_2yrs": rng.poisson(0.3, n).astype(float),
        "revol_util": rng.uniform(0, 100, n),
        "inq_last_6mths": rng.poisson(1, n).astype(float),
        "earliest_cr_line": rng.choice(["Jan-1990", "Jun-2000", "Mar-2005"], size=n),
        DATE_COL: pd.Timestamp("2012-06-01"),
    })
    for c in BUREAU_FEATURE_COLS:
        v = rng.poisson(20, n).astype(float)
        v[rng.random(n) < 0.25] = np.nan                     # eğitimdeki gibi eksikler
        df[c] = v
    return df


def test_api_frame_has_all_33_fields_in_api_units():
    api = IR.api_frame(_raw_frame(200))
    assert len(IR.API_FIELDS) == 33
    assert set(IR.API_FIELDS) <= set(api.columns)
    assert set(BUREAU_FEATURE_COLS) <= set(api.columns)
    assert "earliest_cr_line" not in api.columns and "credit_age_months" in api.columns
    assert set(api["emp_length"].dropna().unique()) <= {0.0, 1.0, 5.0, 10.0}
    assert set(api["home_ownership"]) <= {"RENT", "MORTGAGE", "OWN", "OTHER"}       # NONE -> OTHER
    # temel 13 alan: earliest_cr_line hesap yaşı olarak geçer
    as_raw = {"earliest_cr_line" if c == "credit_age_months" else c for c in IR.BASE_API_FIELDS}
    assert as_raw == set(BASE_FEATURE_COLS)


def test_full_ranges_cover_every_field():
    r = IR.fit_ranges(IR.api_frame(_raw_frame(500)))
    assert set(IR.API_FIELDS) - {"home_ownership", "purpose"} <= set(r["numeric"])
    assert set(r["categorical"]) == {"home_ownership", "purpose"}
    assert {"fico_mean", "loan_to_income"} <= set(r["numeric"])


def test_bounds_learned_only_from_given_frame():
    rng = np.random.default_rng(42)
    train = pd.DataFrame({"x": rng.normal(size=5000)})
    r = IR.fit_ranges(train, numeric=["x"], categorical=[])
    lo, hi = np.quantile(train["x"], [IR.WARN_LOW_Q, IR.WARN_HIGH_Q])
    assert r["numeric"]["x"]["kind"] == "float"
    assert r["numeric"]["x"]["warn_below"] == pytest.approx(lo, abs=1e-4)
    assert r["numeric"]["x"]["warn_above"] == pytest.approx(hi, abs=1e-4)
    before = dict(r["numeric"]["x"])
    other = pd.DataFrame({"x": train["x"] * 100})
    flags = IR.flag_outside(other, r)
    assert r["numeric"]["x"] == before                     # başka küme sınırları değiştirmez
    assert flags["x"].mean() > 0.5


def test_integer_bounds_rounded_outward():
    x = pd.Series(np.r_[np.zeros(500), np.arange(1, 1001)], dtype=float)
    r = IR.fit_numeric(x)
    lo, hi = np.quantile(x, [IR.WARN_LOW_Q, IR.WARN_HIGH_Q])
    assert r["kind"] == "int"
    assert isinstance(r["warn_below"], int) and isinstance(r["warn_above"], int)
    assert r["warn_below"] == int(np.floor(lo)) and r["warn_above"] == int(np.ceil(hi))
    assert r["warn_above"] >= hi and r["warn_below"] <= lo


def test_missing_values_ignored_and_not_flagged():
    rng = np.random.default_rng(42)
    v = rng.normal(size=4000)
    x = pd.Series(np.r_[v, [np.nan] * 1000])
    r = IR.fit_numeric(x)
    assert r["n"] == 5000 and r["n_missing"] == 1000 and r["missing_share"] == pytest.approx(0.2)
    assert r["warn_above"] == pytest.approx(np.quantile(v, IR.WARN_HIGH_Q), abs=1e-4)
    flags = IR.flag_outside(pd.DataFrame({"x": [np.nan, 1e9, -1e9, 0.0]}),
                            {"numeric": {"x": r}, "categorical": {}})
    assert flags["x"].tolist() == [False, True, True, False]


def test_boundary_values_are_inside():
    r = {"numeric": {"x": {"warn_below": 1, "warn_above": 10}}, "categorical": {}}
    flags = IR.flag_outside(pd.DataFrame({"x": [0, 1, 10, 11]}), r)
    assert flags["x"].tolist() == [True, False, False, True]


def test_categorical_unseen_and_infrequent_flagged():
    train = pd.Series(["a"] * 300 + ["b"] * 250 + ["rare"] * 10)
    r = IR.fit_categorical(train, min_frequency=200)
    assert r["levels"] == {"a": 300, "b": 250, "rare": 10}
    assert r["infrequent"] == ["rare"]
    flags = IR.flag_outside(pd.DataFrame({"c": ["a", "b", "rare", "new", None]}),
                            {"numeric": {}, "categorical": {"c": r}})
    assert flags["c"].tolist() == [False, False, True, True, False]


def test_categorical_infrequent_matches_model_rule():
    api = IR.api_frame(_raw_frame(3000))
    r = IR.fit_ranges(api)
    # NONE (%0,1) OTHER'a birleşir ve 200'ün altında kalır; renewable_energy %1 -> ~30 kayıt
    assert "OTHER" in r["categorical"]["home_ownership"]["infrequent"]
    assert r["categorical"]["purpose"]["infrequent"] == ["renewable_energy"]


def test_numeric_table_columns():
    api = IR.api_frame(_raw_frame(300))
    r = IR.fit_ranges(api)
    tab = IR.numeric_table(r, IR.flag_outside(api, r), api)
    assert len(tab) == len(r["numeric"])
    for c in ["field", "warn_below", "warn_above", "missing_share", "valid_share_outside"]:
        assert c in tab.columns
    assert (tab["train_share_outside"] <= 0.01).all()
