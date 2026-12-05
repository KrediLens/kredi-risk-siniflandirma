"""T5.2 aday değişken listesi ve deneme yardımcıları için testler (gerçek veri gerekmez)."""
from pathlib import Path

import numpy as np
import pandas as pd
import pytest

from src.data import candidates
from src.data.leakage import (
    BASE_FEATURE_COLS, BUREAU_FEATURE_COLS, CANDIDATE_CATEGORICAL, CANDIDATE_COLS, CANDIDATE_GROUPS,
    NOT_CANDIDATES, assert_no_leakage, is_leaky,
)
from src.models import feature_selection as fs


def test_candidates_are_not_leaky_and_disjoint():
    assert not [c for c in CANDIDATE_COLS if is_leaky(c)]
    # Benimsenen 20 aday dışında adaylar temel listeyle çakışmaz; benimsenenlerin hepsi aday listesinden gelir
    assert not set(CANDIDATE_COLS) & set(BASE_FEATURE_COLS)
    assert set(BUREAU_FEATURE_COLS) <= set(CANDIDATE_COLS)
    assert not set(CANDIDATE_COLS) & set(NOT_CANDIDATES)
    for forbidden in ("grade", "sub_grade", "int_rate", "installment", "last_credit_pull_d",
                      "last_fico_range_low", "total_pymnt", "recoveries"):
        assert forbidden not in CANDIDATE_COLS
    assert set(CANDIDATE_CATEGORICAL) <= set(CANDIDATE_COLS)
    # Her adayın gerekçesi yazılı olmalı
    assert all(isinstance(v, str) and v for v in CANDIDATE_COLS.values())


def test_assert_no_leakage_candidates_only_when_allowed():
    with pytest.raises(ValueError):
        assert_no_leakage(["tot_cur_bal"])                       # benimsenmemiş aday: varsayılan olarak yasak
    assert_no_leakage(["tot_cur_bal", "cand_num__tot_cur_bal"], allow_candidates=True)
    with pytest.raises(ValueError):
        assert_no_leakage(["int_rate"], allow_candidates=True)   # yasaklı her durumda yasak
    with pytest.raises(ValueError):
        assert_no_leakage(["verification_status"], allow_candidates=True)


def test_candidate_columns_split_and_explicit():
    num, cat = fs.candidate_columns(["history", "state"])
    assert "addr_state" in cat and "addr_state" not in num
    assert set(num) == set(CANDIDATE_GROUPS["history"])
    num, cat = fs.candidate_columns([], explicit=["tot_cur_bal", "addr_state"])
    assert num == ["tot_cur_bal"] and cat == ["addr_state"]


def test_candidate_transformer_learns_from_train_only():
    tr = pd.DataFrame({"tot_cur_bal": [1.0, 2.0, np.nan, 4.0], "addr_state": ["CA", "CA", "NY", "TX"]})
    other = pd.DataFrame({"tot_cur_bal": [np.nan, 100.0], "addr_state": ["CA", "ZZ"]})
    ct = fs.build_candidate_transformer(["tot_cur_bal"], ["addr_state"])
    ct.set_params(cand_cat__min_frequency=1)
    out_tr = ct.fit_transform(tr)
    out_o = ct.transform(other)
    assert all(c.startswith("cand_") for c in out_tr.columns)
    # Eksik değer eğitim medyanıyla (2,0) dolar; diğer kümenin değerleri öğrenmeyi etkilemez
    assert out_o["cand_num__tot_cur_bal"].iloc[0] == pytest.approx(2.0)
    assert out_o["cand_num__missingindicator_tot_cur_bal"].tolist() == [1.0, 0.0]
    assert fs.build_candidate_transformer([], []) is None


def test_candidate_ranking_merges_indicators():
    imp = pd.DataFrame({"feature": ["feat_fico_mean", "cand_num__tot_cur_bal",
                                    "cand_num__missingindicator_tot_cur_bal", "cand_num__mort_acc"],
                        "gain_share": [0.5, 0.2, 0.1, 0.2]})
    r = fs.candidate_ranking(imp)
    assert r.iloc[0]["column"] == "tot_cur_bal" and r.iloc[0]["gain_share"] == pytest.approx(0.3)
    assert "feat_fico_mean" not in r["column"].tolist()


@pytest.mark.parametrize("module", [candidates, fs])
def test_scripts_do_not_touch_locked_data(module):
    src = Path(module.__file__).read_text(encoding="utf-8")
    for bad in ("data/locked", "test_2015", "\"locked\"", "'locked'"):
        assert bad not in src
