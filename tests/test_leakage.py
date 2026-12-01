import pandas as pd
import pytest

from src.data.leakage import (
    FEATURE_COLS, INSTITUTION_RISK_COLS, POST_LOAN_COLS, assert_no_leakage, is_leaky,
)


def test_whitelist_is_clean():
    assert not [c for c in FEATURE_COLS if is_leaky(c)]


@pytest.mark.parametrize("col", list(INSTITUTION_RISK_COLS) + list(POST_LOAN_COLS))
def test_known_leaky_columns_rejected(col):
    with pytest.raises(ValueError):
        assert_no_leakage(FEATURE_COLS + [col])


@pytest.mark.parametrize("col", ["hardship_status", "settlement_amount", "hardship_dpd"])
def test_prefix_rule(col):
    assert is_leaky(col)


def test_unknown_column_rejected():
    with pytest.raises(ValueError):
        assert_no_leakage(FEATURE_COLS + ["mths_since_recent_bc"])


def test_processed_files_have_no_leakage(tmp_path):
    """data/processed varsa gerçek çıktıları da denetle."""
    from pathlib import Path
    for f in Path("data/processed").glob("*.parquet"):
        cols = pd.read_parquet(f).columns
        assert not [c for c in cols if c in INSTITUTION_RISK_COLS or c in POST_LOAN_COLS]
