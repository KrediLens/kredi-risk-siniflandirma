"""T3.1 ön işleme hattı birim testleri (sentetik veriyle; gerçek veri gerekmez)."""
import joblib
import numpy as np
import pandas as pd
import pytest

from src.data.leakage import assert_no_leakage, is_leaky
from src.models.preprocessing import (
    DERIVED_OUTPUT_COLS, FeatureDeriver, build_preprocessor, load_split, split_valid_ab,
)

EMP_LEVELS = ["< 1 year", "1 year", "3 years", "5 years", "10+ years", None]


def make_df(n=400, seed=42, loan_shift=0.0, inc_scale=1.0):
    rng = np.random.default_rng(seed)
    low = rng.choice(np.arange(660, 800, 5), n).astype(float)
    return pd.DataFrame({
        "id": [f"{seed}-{i}" for i in range(n)],
        "issue_d": pd.Timestamp("2012-06-01"),
        "loan_amnt": rng.uniform(1000, 35000, n) + loan_shift,
        "annual_inc": rng.lognormal(11, 0.5, n) * inc_scale,
        "dti": rng.uniform(0, 35, n),
        "emp_length": rng.choice(np.array(EMP_LEVELS, dtype=object), n),
        "home_ownership": rng.choice(["RENT", "MORTGAGE", "OWN"], n),
        "purpose": rng.choice(["credit_card", "debt_consolidation", "car"], n),
        "fico_range_low": low,
        "fico_range_high": low + 4,
        "open_acc": rng.integers(1, 30, n).astype(float),
        "delinq_2yrs": rng.integers(0, 3, n).astype(float),
        "revol_util": rng.uniform(0, 100, n),
        "inq_last_6mths": rng.integers(0, 6, n).astype(float),
        "earliest_cr_line": rng.choice(["Jan-2000", "Mar-1995", "Nov-2005"], n),
        "target": rng.integers(0, 2, n),
    })


def fitted(df=None, **kw):
    kw.setdefault("min_frequency", 5)
    pipe = build_preprocessor(**kw)
    pipe.fit((df if df is not None else make_df()).drop(columns="target"))
    return pipe


# --- 1. Parametreler yalnızca eğitimden öğrenilir ---------------------------
def test_params_learned_from_train_only():
    A, B = make_df(seed=1), make_df(seed=2, loan_shift=50_000, inc_scale=10)
    pipe = fitted(A, scale=True)
    num = pipe.named_steps["columns"].named_transformers_["num"]
    inc = pipe.named_steps["columns"].named_transformers_["income"]
    mean_before = num.named_steps["scale"].mean_.copy()
    clip_before = inc.named_steps["clip"].upper_.copy()

    Z = pipe.transform(B.drop(columns="target"))

    # transform parametreleri değiştirmez
    np.testing.assert_array_equal(num.named_steps["scale"].mean_, mean_before)
    np.testing.assert_array_equal(inc.named_steps["clip"].upper_, clip_before)
    # ölçek A'nın istatistikleriyle uygulanır (B kendi ortalamasıyla ölçeklenmez)
    expected = (B["loan_amnt"] - A["loan_amnt"].mean()) / A["loan_amnt"].std(ddof=0)
    np.testing.assert_allclose(Z["loan_amnt"].to_numpy(), expected.to_numpy(), rtol=1e-9)
    assert Z["loan_amnt"].mean() > 5          # B kaydırılmış: ortalaması 0'a çekilmemiş
    np.testing.assert_allclose(clip_before[0], np.quantile(A["annual_inc"], 0.99))


# --- 2. Sızıntı yok ---------------------------------------------------------
def test_output_has_no_leakage():
    pipe = fitted()
    derived = pipe.named_steps["derive"].transform(make_df().drop(columns="target"))
    assert list(derived.columns) == DERIVED_OUTPUT_COLS
    assert_no_leakage(derived.columns)
    assert not [c for c in pipe.get_feature_names_out() if is_leaky(c)]


@pytest.mark.parametrize("col", ["int_rate", "grade", "sub_grade", "installment",
                                 "total_pymnt", "recoveries", "last_fico_range_high", "hardship_flag"])
def test_leaky_input_rejected(col):
    df = make_df().drop(columns="target")
    with pytest.raises(ValueError):
        build_preprocessor(min_frequency=5).fit(df.assign(**{col: 1.0}))
    pipe = fitted()
    with pytest.raises(ValueError):
        pipe.transform(df.assign(**{col: 1.0}))


def test_missing_required_column_rejected():
    with pytest.raises(KeyError):
        build_preprocessor(min_frequency=5).fit(make_df().drop(columns=["target", "dti"]))


# --- 3. Eksik değerlerle çalışma -------------------------------------------
def test_works_with_missing_values():
    pipe = fitted()
    B = make_df(seed=7, n=50).drop(columns="target")
    feature_cols = [c for c in B.columns if c not in ("id", "issue_d")]
    B.loc[:9, feature_cols] = np.nan
    Z = pipe.transform(B)
    assert not Z.isna().any().any()
    assert (Z.loc[:9, "feat_emp_length_missing"] == 1).all()
    # eksik kategorik -> "bilinmiyor" (eğitimde görülmedi -> bilinmeyen; hata yok)
    assert Z.shape[0] == 50


def test_train_with_missing_values():
    A = make_df()
    A.loc[::7, ["annual_inc", "revol_util", "dti"]] = np.nan
    Z = fitted(A).transform(A.drop(columns="target"))
    assert not Z.isna().any().any()


# --- 4. Görülmemiş seviyeler ------------------------------------------------
def test_unseen_categories():
    A = make_df(n=400)
    A.loc[:2, "purpose"] = "renewable_energy"          # seyrek seviye -> infrequent
    pipe = fitted(A, min_frequency=5)
    B = make_df(seed=9, n=5).drop(columns="target")
    B["home_ownership"] = ["ANY", "NONE", "OTHER", "RENT", "rent"]
    B["purpose"] = ["yeni_amac", "car", "renewable_energy", "car", "credit_card"]
    Z = pipe.transform(B)
    purpose_cols = [c for c in Z.columns if c.startswith("purpose_")]
    assert "purpose_infrequent_sklearn" in purpose_cols
    assert Z.loc[0, "purpose_infrequent_sklearn"] == 1    # görülmemiş -> infrequent
    assert Z.loc[2, "purpose_infrequent_sklearn"] == 1    # seyrek -> infrequent
    assert (Z[purpose_cols].sum(axis=1) == 1).all()


# --- 5. Dönüşüm doğruluğu ---------------------------------------------------
def derive_one(**overrides):
    row = make_df(n=1).drop(columns="target")
    for k, v in overrides.items():
        row[k] = pd.Series([v], dtype=object if isinstance(v, str) or v is None else None)
    return FeatureDeriver().fit(row).transform(row).iloc[0]


@pytest.mark.parametrize("text,expected", [("< 1 year", 0), ("1 year", 1), ("7 years", 7), ("10+ years", 10)])
def test_emp_length_mapping(text, expected):
    r = derive_one(emp_length=text)
    assert r["feat_emp_length_num"] == expected and r["feat_emp_length_missing"] == 0


def test_emp_length_missing_flag():
    r = derive_one(emp_length=None)
    assert np.isnan(r["feat_emp_length_num"]) and r["feat_emp_length_missing"] == 1


def test_credit_age_months():
    r = derive_one(earliest_cr_line="Jan-2000")   # issue_d = 2012-06
    assert r["feat_credit_age_months"] == 12 * 12 + 5


def test_revol_util_text_parsed():
    assert derive_one(revol_util="45.3%")["revol_util"] == pytest.approx(45.3)


def test_fico_mean_and_ratio():
    r = derive_one(fico_range_low=700.0, fico_range_high=704.0, loan_amnt=10000.0, annual_inc=50000.0)
    assert r["feat_fico_mean"] == 702 and r["feat_loan_to_income"] == pytest.approx(0.2)


def test_zero_income_ratio_is_missing():
    assert np.isnan(derive_one(annual_inc=0.0)["feat_loan_to_income"])


def test_home_ownership_merge():
    for raw in ["NONE", "ANY"]:
        assert derive_one(home_ownership=raw)["home_ownership"] == "OTHER"


def test_annual_inc_clipped_at_train_quantile():
    A = make_df()
    pipe = fitted(A, scale=False)
    cap = np.quantile(A["annual_inc"], 0.99)
    B = make_df(n=2, seed=5).drop(columns="target")
    B["annual_inc"] = [1e9, 30000.0]
    Z = pipe.transform(B)
    assert Z.loc[0, "annual_inc"] == pytest.approx(np.log1p(cap))
    assert Z.loc[1, "annual_inc"] == pytest.approx(np.log1p(30000.0))


# --- 6. Kaydedilebilirlik ve yükleme kuralları ------------------------------
def test_joblib_roundtrip(tmp_path):
    pipe = fitted()
    X = make_df(seed=3, n=30).drop(columns="target")
    joblib.dump(pipe, tmp_path / "pre.joblib")
    loaded = joblib.load(tmp_path / "pre.joblib")
    pd.testing.assert_frame_equal(pipe.transform(X), loaded.transform(X))


def test_split_valid_ab_by_month():
    X = make_df(n=24).drop(columns="target")
    X["issue_d"] = pd.to_datetime([f"2014-{m:02d}-01" for m in range(1, 13)] * 2)
    y = pd.Series(np.arange(24) % 2, index=X.index)
    XA, yA, XB, yB = split_valid_ab(X, y)
    assert (XA["issue_d"].dt.month <= 6).all() and (XB["issue_d"].dt.month >= 7).all()
    assert len(XA) + len(XB) == len(X) and set(XA.index).isdisjoint(XB.index)
    assert yA.index.equals(XA.index) and yB.index.equals(XB.index)


def test_split_valid_ab_rejects_other_years():
    X = make_df(n=5).drop(columns="target")      # issue_d = 2012
    with pytest.raises(ValueError):
        split_valid_ab(X, pd.Series(np.zeros(5), index=X.index))


@pytest.mark.parametrize("name", ["test", "test_2015", "locked"])
def test_load_split_rejects_non_train_valid(name):
    with pytest.raises(ValueError):
        load_split(name)


# --- 4. T5.2 büro alanları (extra_cols) ---------------------------------------
EXTRA = ["acc_open_past_24mths", "bc_util", "mths_since_last_delinq"]


def make_df_bureau(n=400, seed=42, missing_share=0.3):
    df = make_df(n=n, seed=seed)
    rng = np.random.default_rng(seed + 100)
    df["acc_open_past_24mths"] = rng.integers(0, 15, n).astype(float)
    df["bc_util"] = rng.uniform(0, 100, n)
    df["mths_since_last_delinq"] = np.where(rng.uniform(size=n) < missing_share, np.nan, rng.integers(1, 80, n))
    return df


def test_extra_cols_imputed_from_train_with_indicator():
    A = make_df_bureau(seed=1)
    B = make_df_bureau(seed=2, missing_share=0.9)
    pipe = build_preprocessor(scale=False, min_frequency=5, extra_cols=EXTRA).fit(A.drop(columns="target"))
    Z = pipe.transform(B.drop(columns="target"))
    med = A["mths_since_last_delinq"].median()
    filled = Z.loc[B["mths_since_last_delinq"].isna().to_numpy(), "mths_since_last_delinq"]
    assert np.allclose(filled, med)                                 # B'nin değil A'nın medyanı
    assert "missingindicator_mths_since_last_delinq" in Z.columns   # eğitimde eksiği olan sütuna gösterge
    assert "missingindicator_bc_util" not in Z.columns              # eğitimde eksiği olmayana gösterge yok
    assert not Z.isna().any().any()
    assert not [c for c in pipe.get_feature_names_out() if is_leaky(c)]


def test_extra_cols_required_and_whitelisted():
    df = make_df_bureau().drop(columns="target")
    with pytest.raises(KeyError):
        build_preprocessor(min_frequency=5, extra_cols=EXTRA).fit(df.drop(columns="bc_util"))
    with pytest.raises(ValueError):                                  # beyaz listede olmayan ek sütun
        build_preprocessor(min_frequency=5, extra_cols=["tot_cur_bal"]).fit(df.assign(tot_cur_bal=1.0))


def test_base_pipeline_ignores_bureau_columns():
    """13 sütunlu hat büro sütunlarını görmezden gelir ve onlar olmadan da çalışır (eski modeller / arka uç)."""
    df = make_df_bureau().drop(columns="target")
    pipe = build_preprocessor(min_frequency=5).fit(df)
    base_only = df.drop(columns=EXTRA)
    pd.testing.assert_frame_equal(pipe.transform(df), pipe.transform(base_only))


def test_old_pickles_without_extra_cols_still_work(tmp_path):
    """T5.2 öncesi kaydedilmiş FeatureDeriver'da extra_cols özniteliği yoktur; yüklenince boş sayılmalı."""
    df = make_df().drop(columns="target")
    pipe = build_preprocessor(min_frequency=5).fit(df)
    del pipe.named_steps["derive"].__dict__["extra_cols"]           # eski dosyayı taklit et
    path = tmp_path / "old.joblib"
    joblib.dump(pipe, path)
    loaded = joblib.load(path)
    assert loaded.named_steps["derive"].extra_cols == ()
    pd.testing.assert_frame_equal(loaded.transform(df), build_preprocessor(min_frequency=5).fit(df).transform(df))
