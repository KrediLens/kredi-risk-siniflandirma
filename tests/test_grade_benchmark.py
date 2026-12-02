"""src/evaluation/grade_benchmark.py birim testleri (sentetik veriyle; gerçek veri gerekmez)."""
import numpy as np
import pandas as pd
import pytest

from src.evaluation.grade_benchmark import (
    GRADE_RANK, compare_model_vs_grade, encode_grade, evaluate_institution_grade,
    load_grade_benchmark,
)


# --- encode_grade ------------------------------------------------------------
def test_encode_grade_order_and_range():
    enc = encode_grade(["A", "B", "C", "D", "E", "F", "G"])
    assert list(enc) == [1, 2, 3, 4, 5, 6, 7]
    assert enc.min() == 1 and enc.max() == 7


def test_encode_grade_case_and_whitespace_insensitive():
    assert list(encode_grade([" a ", "g"])) == [GRADE_RANK["A"], GRADE_RANK["G"]]


def test_encode_grade_rejects_unknown_value():
    with pytest.raises(ValueError):
        encode_grade(["A", "H"])
    with pytest.raises(ValueError):
        encode_grade(["A1"])   # alt not (sub_grade) burada desteklenmez


# --- evaluate_institution_grade ----------------------------------------------
@pytest.fixture
def grade_data():
    """Sürekli bir gizli risk değişkeninden türetilmiş sentetik veri: kurum notu bu değişkeni 7
    eşit dilime bölerek kabalaştırır (gerçek LendingClub notunun sürekli riski gruplaması gibi);
    gerçek batık olasılığı dilimle değil sürekli değişkenle belirlenir."""
    rng = np.random.default_rng(42)
    n = 14000
    latent = rng.uniform(0, 1, n)            # gerçek, sürekli risk değişkeni
    true_risk = 0.05 + 0.5 * latent
    y = (rng.uniform(size=n) < true_risk).astype(int)
    grades = np.array(list(GRADE_RANK))[np.clip((latent * 7).astype(int), 0, 6)]
    return y, grades, latent


def test_institution_grade_detects_real_signal(grade_data):
    y, grades, _ = grade_data
    r = evaluate_institution_grade(y, grades, n_boot=200)
    assert 0.5 < r["point"]["roc_auc"] < 1.0
    assert r["bootstrap_ci"]["roc_auc"]["ci_low"] > 0.5   # anlamlı ayırt etme
    assert set(r["not_applicable"]["metrics"]) == {"brier", "log_loss", "ece"}


def test_institution_grade_no_signal_near_half():
    rng = np.random.default_rng(0)
    grades = rng.choice(list(GRADE_RANK), 5000)
    y = rng.integers(0, 2, 5000)   # not ile bağımsız hedef
    r = evaluate_institution_grade(y, grades, n_boot=200)
    assert abs(r["point"]["roc_auc"] - 0.5) < 0.03


# --- compare_model_vs_grade ----------------------------------------------------
def test_compare_detects_better_model(grade_data):
    # Model, notun kabalaştırdığı sürekli değişkeni tam çözünürlükle görür; bu yüzden notu geçmesi
    # beklenir (kabalaştırma/dilimleme bir sıralama ölçütünün ayırt etme gücünü yalnızca azaltabilir).
    y, grades, latent = grade_data
    r = compare_model_vs_grade(y, latent, grades, n_boot=200)
    assert r["roc_auc"]["diff"] > 0
    assert r["roc_auc"]["ci_low"] > 0   # model notu anlamlı biçimde geçiyor


def test_compare_identical_rank_gives_zero_diff():
    # Model skoru notun kendisiyle (sıra olarak) birebir aynıysa fark sıfır olmalı
    rng = np.random.default_rng(2)
    grades = rng.choice(list(GRADE_RANK), 2000)
    y = rng.integers(0, 2, 2000)
    model_score = encode_grade(grades)
    r = compare_model_vs_grade(y, model_score, grades, n_boot=100)
    assert r["roc_auc"]["diff"] == 0 and r["ks"]["diff"] == 0


# --- load_grade_benchmark: zaman süzme ve test kümesi kilidi -------------------
@pytest.fixture
def benchmark_parquet(tmp_path):
    root = tmp_path
    (root / "data" / "benchmark").mkdir(parents=True)
    df = pd.DataFrame({
        "id": [f"id{i}" for i in range(6)],
        "issue_d": pd.to_datetime(["2012-01-01", "2013-06-01", "2014-02-01", "2014-09-01",
                                   "2015-01-01", "2015-12-01"]),
        "grade": ["A", "B", "C", "D", "E", "F"],
        "target": [0, 1, 0, 1, 0, 1],
    })
    df.to_parquet(root / "data" / "benchmark" / "grade_benchmark.parquet", index=False)
    return root


def test_load_grade_benchmark_filters_by_year(benchmark_parquet):
    train = load_grade_benchmark("train", root=benchmark_parquet)
    valid = load_grade_benchmark("valid", root=benchmark_parquet)
    assert sorted(train["id"]) == ["id0", "id1"]
    assert sorted(valid["id"]) == ["id2", "id3"]
    # 2015 (test) hiçbir split tarafından döndürülmez
    assert "id4" not in set(train["id"]) | set(valid["id"])
    assert "id5" not in set(train["id"]) | set(valid["id"])


def test_load_grade_benchmark_rejects_test_split(benchmark_parquet):
    with pytest.raises(ValueError):
        load_grade_benchmark("test", root=benchmark_parquet)
    with pytest.raises(ValueError):
        load_grade_benchmark("locked", root=benchmark_parquet)
