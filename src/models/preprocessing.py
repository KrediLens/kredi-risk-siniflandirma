"""KrediLens — İP 3 ön işleme hattı (T3.1).

Hat iki adımdan oluşur (Hafta 3 raporu, Bölüm 2.1; CLAUDE.md Bölüm 3 dönüşüm tablosu):
  1) FeatureDeriver: öğrenilen parametresi olmayan özellik türetme (emp_length sayıya, FICO ortalaması,
     hesap yaşı, tutar/gelir, ev sahipliği birleştirme, revol_util ayrıştırma). issue_d burada düşer.
  2) ColumnTransformer: medyan doldurma, annual_inc için %99 kırpma + log1p, standartlaştırma,
     kategorik one-hot (seyrek ve görülmemiş seviyeler tek "infrequent" sütununda).

Kural: hat yalnızca EĞİTİM kümesinde fit edilir; doğrulama, test ve canlı başvurulara yalnızca transform.

Notlar:
  - dti ve revol_util kırpılmaz (dönüşüm tablosunda "doğrudan"). EDA: eğitimde dti ≤ 35 iken 2014'te
    dti > 35 kayıtlar var; revol_util > 100 olan 806 kayıt var (reports/eda_summary.json).
  - Canlı tahminde issue_d olarak başvuru tarihi verilmelidir (hesap yaşı için) — arka uç notu (Dila).

Kullanım:
    python -m src.models.preprocessing            # eğitimde fit, doğrulamada denetim, parametre raporu
"""
from __future__ import annotations

import argparse
import json
from pathlib import Path

import numpy as np
import pandas as pd
import sklearn
from sklearn.base import BaseEstimator, OneToOneFeatureMixin, TransformerMixin
from sklearn.compose import ColumnTransformer
from sklearn.impute import SimpleImputer
from sklearn.pipeline import Pipeline
from sklearn.preprocessing import FunctionTransformer, OneHotEncoder, StandardScaler

from src.data.leakage import BASE_FEATURE_COLS, DATE_COL, FEATURE_COLS, ID_COL, assert_no_leakage, is_leaky

PROJECT_ROOT = Path(__file__).resolve().parents[2]
TARGET = "target"
META_COLS = {ID_COL, DATE_COL, TARGET}   # girdide bulunabilir, modele girmez

DEFAULT_MIN_FREQUENCY = 200   # seyrek seviye eşiği (kayıt sayısı); seviye listesi eğitimden öğrenilir
CLIP_QUANTILE = 0.99          # annual_inc üst kırpma dilimi; sınır değeri eğitimden öğrenilir
UNKNOWN_LEVEL = "bilinmiyor"

# FeatureDeriver çıktısındaki sütun grupları
NUMERIC_COLS = [
    "loan_amnt", "dti", "open_acc", "delinq_2yrs", "revol_util", "inq_last_6mths",
    "feat_fico_mean", "feat_credit_age_months", "feat_emp_length_num", "feat_loan_to_income",
]
INCOME_COLS = ["annual_inc"]
FLAG_COLS = ["feat_emp_length_missing"]
CATEGORICAL_COLS = ["home_ownership", "purpose"]
DERIVED_OUTPUT_COLS = NUMERIC_COLS + INCOME_COLS + FLAG_COLS + CATEGORICAL_COLS

HOME_OWNERSHIP_MERGE = {"NONE": "OTHER", "ANY": "OTHER"}

SPLIT_PATHS = {
    "train": Path("data") / "processed" / "train_2007_2013.parquet",
    "valid": Path("data") / "processed" / "valid_2014.parquet",
}


# ---------------------------------------------------------------------------
# Veri yükleme (test kümesi bu fonksiyonla yüklenemez)
# ---------------------------------------------------------------------------
def load_split(name: str, root: Path | None = None) -> tuple[pd.DataFrame, pd.Series]:
    """Eğitim ya da doğrulama kümesini (X, y) olarak döndürür. 'locked' altındaki dosyalar reddedilir."""
    if name not in SPLIT_PATHS:
        raise ValueError(f"Bilinmeyen küme: {name!r}. Yalnızca {sorted(SPLIT_PATHS)} yüklenebilir.")
    path = (root or PROJECT_ROOT) / SPLIT_PATHS[name]
    if "locked" in path.parts:
        raise PermissionError(f"Kilitli veri yüklenemez: {path}")
    df = pd.read_parquet(path)
    return df.drop(columns=[TARGET]), df[TARGET]


def split_valid_ab(X: pd.DataFrame, y: pd.Series):
    """Doğrulama kümesini zamana göre ikiye böler (CLAUDE.md Bölüm 2):
    A = Ocak–Haziran 2014 (erken durdurma / kalibratör uydurma), B = Temmuz–Aralık 2014 (değerlendirme).
    Dönüş: (X_A, y_A, X_B, y_B)."""
    issue = pd.to_datetime(X[DATE_COL])
    if not (issue.dt.year == 2014).all():
        raise ValueError("split_valid_ab yalnızca 2014 doğrulama kümesine uygulanır")
    in_a = issue.dt.month <= 6
    return X[in_a], y[in_a], X[~in_a], y[~in_a]


# ---------------------------------------------------------------------------
# Yardımcı ayrıştırıcılar
# ---------------------------------------------------------------------------
def _parse_emp_length(s: pd.Series) -> pd.Series:
    """'< 1 year' -> 0, '10+ years' -> 10, 'N years' -> N; eksik -> NaN."""
    s = s.astype("string").str.strip()
    num = pd.to_numeric(s.str.extract(r"(\d+)", expand=False), errors="coerce").astype(float)
    return num.mask(s.str.startswith("<").fillna(False).astype(bool), 0.0)


def _parse_month(s: pd.Series) -> pd.Series:
    """'Jan-2000' biçimi; tarih türü ya da başka biçimler de kabul edilir (canlı girdi için)."""
    if pd.api.types.is_datetime64_any_dtype(s):
        return s
    out = pd.to_datetime(s, format="%b-%Y", errors="coerce")
    rest = out.isna() & s.notna()
    if rest.any():
        out[rest] = pd.to_datetime(s[rest], errors="coerce")
    return out


def _parse_percent(s: pd.Series) -> pd.Series:
    """revol_util: metinse '%' kaldırılıp sayıya çevrilir, sayısalsa olduğu gibi kalır."""
    if pd.api.types.is_numeric_dtype(s):
        return s.astype(float)
    return pd.to_numeric(s.astype("string").str.replace("%", "", regex=False).str.strip(),
                         errors="coerce").astype(float)


def _check_input_columns(X: pd.DataFrame, extra_cols=()) -> None:
    if not isinstance(X, pd.DataFrame):
        raise TypeError("Ön işleme hattı pandas DataFrame bekler.")
    leaky = [c for c in X.columns if c not in META_COLS and is_leaky(c)]
    if leaky:
        raise ValueError(f"Sızıntı sütunu ön işleme girdisinde: {leaky}")
    not_allowed = [c for c in extra_cols if c not in FEATURE_COLS]
    if not_allowed:
        raise ValueError(f"Beyaz listede (FEATURE_COLS) olmayan ek sütun: {not_allowed}")
    missing = [c for c in [*BASE_FEATURE_COLS, *extra_cols, DATE_COL] if c not in X.columns]
    if missing:
        raise KeyError(f"Girdide eksik sütun(lar): {missing}")


# ---------------------------------------------------------------------------
# Özel dönüştürücüler
# ---------------------------------------------------------------------------
class FeatureDeriver(TransformerMixin, BaseEstimator):
    """Öğrenilen parametresi olmayan özellik türetme. Çıktı: DERIVED_OUTPUT_COLS + extra_cols (issue_d düşer).

    extra_cols: temel 13 sütunun dışında sayısal olarak doğrudan geçirilecek beyaz liste sütunları
    (T5.2 büro alanları). Bu bilgi model dosyasının içinde saklanır; extra_cols içermeyen eski model dosyaları
    yüklendiğinde boş kabul edilir, böylece 13 sütunlu modeller değişmeden çalışır.
    """

    def __init__(self, extra_cols=()):
        self.extra_cols = extra_cols

    def __setstate__(self, state):
        super().__setstate__(state)
        if "extra_cols" not in self.__dict__:      # T5.2 öncesi kaydedilmiş model dosyaları
            self.extra_cols = ()

    def required_columns(self) -> list[str]:
        """Bu dönüştürücünün girdide beklediği ham sütunlar (issue_d dahil)."""
        return [*BASE_FEATURE_COLS, *self.extra_cols, DATE_COL]

    def output_columns(self) -> list[str]:
        return [*DERIVED_OUTPUT_COLS, *self.extra_cols]

    def fit(self, X, y=None):
        _check_input_columns(X, self.extra_cols)
        self.n_features_in_ = X.shape[1]
        return self

    def transform(self, X):
        _check_input_columns(X, self.extra_cols)
        issue = _parse_month(X[DATE_COL])
        ecl = _parse_month(X["earliest_cr_line"])
        annual_inc = pd.to_numeric(X["annual_inc"], errors="coerce").astype(float)
        loan_amnt = pd.to_numeric(X["loan_amnt"], errors="coerce").astype(float)

        out = pd.DataFrame(index=X.index)
        for c in ["loan_amnt", "dti", "open_acc", "delinq_2yrs", "inq_last_6mths"]:
            out[c] = pd.to_numeric(X[c], errors="coerce").astype(float)
        out["revol_util"] = _parse_percent(X["revol_util"])
        out["feat_fico_mean"] = (pd.to_numeric(X["fico_range_low"], errors="coerce")
                                 + pd.to_numeric(X["fico_range_high"], errors="coerce")).astype(float) / 2
        out["feat_credit_age_months"] = ((issue.dt.year - ecl.dt.year) * 12
                                         + (issue.dt.month - ecl.dt.month)).astype(float)
        emp = _parse_emp_length(X["emp_length"])
        out["feat_emp_length_num"] = emp
        out["feat_loan_to_income"] = loan_amnt / annual_inc.where(annual_inc > 0)
        out["annual_inc"] = annual_inc
        out["feat_emp_length_missing"] = emp.isna().astype(float)

        home = X["home_ownership"].astype("string").str.strip().str.upper().replace(HOME_OWNERSHIP_MERGE)
        purpose = X["purpose"].astype("string").str.strip()
        # Kategorik eksikler sabit bir seviyeyle doldurulur (öğrenilen parametre değil)
        out["home_ownership"] = home.fillna(UNKNOWN_LEVEL).astype(object)
        out["purpose"] = purpose.fillna(UNKNOWN_LEVEL).astype(object)

        for c in self.extra_cols:                   # büro alanları: sayıya çevrilir, eksikler korunur
            out[c] = pd.to_numeric(X[c], errors="coerce").astype(float)

        out = out[self.output_columns()]
        assert_no_leakage(out.columns)
        return out

    def get_feature_names_out(self, input_features=None):
        return np.asarray(self.output_columns(), dtype=object)


class QuantileClipper(OneToOneFeatureMixin, TransformerMixin, BaseEstimator):
    """Üst sınırı eğitim kümesinin `quantile` diliminden öğrenip kırpar; eksik değerler korunur."""

    def __init__(self, quantile: float = CLIP_QUANTILE):
        self.quantile = quantile

    def fit(self, X, y=None):
        if hasattr(X, "columns"):
            self.feature_names_in_ = np.asarray(X.columns, dtype=object)
        arr = np.asarray(X, dtype=float)
        self.n_features_in_ = arr.shape[1]
        self.upper_ = np.nanquantile(arr, self.quantile, axis=0)
        return self

    def transform(self, X):
        arr = np.asarray(X, dtype=float)
        return np.minimum(arr, self.upper_)   # NaN olduğu gibi kalır


# ---------------------------------------------------------------------------
# Hat
# ---------------------------------------------------------------------------
def build_preprocessor(scale: bool = True, min_frequency: int = DEFAULT_MIN_FREQUENCY,
                       extra_cols=()) -> Pipeline:
    """Ön işleme hattını kurar (fit edilmemiş). scale=False ağaç modelleri için standartlaştırmayı kapatır.

    extra_cols verilirse (T5.2 büro alanları) bu sütunlar eğitim medyanıyla doldurulur ve eğitimde eksik değeri
    olanlar için eksiklik göstergesi (missingindicator_<sütun>) eklenir.
    """
    extra_cols = tuple(extra_cols)
    scaler = (lambda: StandardScaler()) if scale else (lambda: "passthrough")
    numeric = Pipeline([("impute", SimpleImputer(strategy="median")), ("scale", scaler())])
    income = Pipeline([
        ("clip", QuantileClipper(CLIP_QUANTILE)),
        ("impute", SimpleImputer(strategy="median")),
        ("log", FunctionTransformer(np.log1p, feature_names_out="one-to-one")),
        ("scale", scaler()),
    ])
    categorical = OneHotEncoder(min_frequency=min_frequency, handle_unknown="infrequent_if_exist",
                                sparse_output=False, dtype=float)
    parts = [("num", numeric, NUMERIC_COLS),
             ("income", income, INCOME_COLS),
             ("flag", "passthrough", FLAG_COLS),
             ("cat", categorical, CATEGORICAL_COLS)]
    if extra_cols:
        bureau = Pipeline([("impute", SimpleImputer(strategy="median", add_indicator=True)), ("scale", scaler())])
        parts.append(("bureau", bureau, list(extra_cols)))
    columns = ColumnTransformer(parts, remainder="drop", verbose_feature_names_out=False)
    pipe = Pipeline([("derive", FeatureDeriver(extra_cols=extra_cols)), ("columns", columns)])
    return pipe.set_output(transform="pandas")


def preprocessing_params(pipe: Pipeline) -> dict:
    """Fit edilmiş hattın eğitimden öğrendiği parametreleri sözlük olarak döndürür."""
    ct = pipe.named_steps["columns"]
    num, inc, cat = ct.named_transformers_["num"], ct.named_transformers_["income"], ct.named_transformers_["cat"]

    def scaler_params(p, cols):
        s = p.named_steps["scale"]
        if s == "passthrough":
            return None
        return {c: {"mean": float(m), "scale": float(sd)} for c, m, sd in zip(cols, s.mean_, s.scale_)}

    return {
        "numeric_medians": dict(zip(NUMERIC_COLS, map(float, num.named_steps["impute"].statistics_))),
        "numeric_scaler": scaler_params(num, NUMERIC_COLS),
        "annual_inc": {
            "clip_quantile": CLIP_QUANTILE,
            "clip_upper": float(inc.named_steps["clip"].upper_[0]),
            "median_after_clip": float(inc.named_steps["impute"].statistics_[0]),
            "scaler_on_log1p": scaler_params(inc, INCOME_COLS),
        },
        "categorical": {
            col: {
                "min_frequency": cat.min_frequency,
                "categories": [str(v) for v in cats],
                "infrequent": [str(v) for v in (inf if inf is not None else [])],
            }
            for col, cats, inf in zip(CATEGORICAL_COLS, cat.categories_, cat.infrequent_categories_)
        },
        "output_features": [str(c) for c in pipe.get_feature_names_out()],
    }


# ---------------------------------------------------------------------------
# CLI: eğitimde fit, doğrulamada denetim, parametre raporu
# ---------------------------------------------------------------------------
def main(min_frequency: int, out: str) -> None:
    X_tr, _ = load_split("train")
    X_va, _ = load_split("valid")

    pipe = build_preprocessor(scale=True, min_frequency=min_frequency)
    Z_tr = pipe.fit_transform(X_tr)       # parametreler yalnızca burada öğrenilir
    Z_va = pipe.transform(X_va)

    assert list(Z_tr.columns) == list(Z_va.columns), "Eğitim ve doğrulama çıktı sütunları farklı"
    assert not Z_tr.isna().any().any() and not Z_va.isna().any().any(), "Çıktıda eksik değer kaldı"
    assert not [c for c in Z_tr.columns if is_leaky(c)]

    infreq_cols = [c for c in Z_tr.columns if c.endswith("_infrequent_sklearn")]
    report = {
        "task": "T3.1 ön işleme hattı",
        "sklearn_version": sklearn.__version__,
        "fit_on": str(SPLIT_PATHS["train"]), "transform_checked_on": str(SPLIT_PATHS["valid"]),
        "n_train": len(X_tr), "n_valid": len(X_va),
        "n_input_features": len(BASE_FEATURE_COLS), "n_output_features": Z_tr.shape[1],
        "output_has_nan": {"train": False, "valid": False},
        "infrequent_share": {c: {"train": float(Z_tr[c].mean()), "valid": float(Z_va[c].mean())}
                             for c in infreq_cols},
        "params": preprocessing_params(pipe),
    }
    out_path = PROJECT_ROOT / out
    out_path.parent.mkdir(parents=True, exist_ok=True)
    out_path.write_text(json.dumps(report, indent=2, ensure_ascii=False), encoding="utf-8")
    print(f"{Z_tr.shape[1]} özellik üretildi; parametreler: {out_path.relative_to(PROJECT_ROOT)}")


if __name__ == "__main__":
    p = argparse.ArgumentParser(description="KrediLens T3.1 ön işleme hattı — parametre raporu")
    p.add_argument("--min-frequency", type=int, default=DEFAULT_MIN_FREQUENCY,
                   help="Seyrek kategori eşiği (eğitimde bu sayının altındaki seviyeler birleşir)")
    p.add_argument("--out", default="reports/preprocessing_params.json")
    a = p.parse_args()
    main(a.min_frequency, a.out)
