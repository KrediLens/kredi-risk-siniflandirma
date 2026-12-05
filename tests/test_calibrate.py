"""T4.3 kalibrasyon birim testleri (sentetik veriyle; gerçek veri gerekmez)."""
from pathlib import Path

import joblib
import lightgbm as lgb
import numpy as np
import pandas as pd
import pytest
from sklearn.pipeline import Pipeline
from sklearn.preprocessing import FunctionTransformer

from src.evaluation.metrics import roc_auc
from src.models import calibrate


def synthetic(n, seed, shift=0.0):
    rng = np.random.default_rng(seed)
    X = pd.DataFrame(rng.normal(size=(n, 4)), columns=list("abcd"))
    logit = -2 + 1.0 * X["a"] - 0.7 * X["b"] + shift
    y = pd.Series((rng.uniform(size=n) < 1 / (1 + np.exp(-logit))).astype(int))
    return X, y


@pytest.fixture(scope="module")
def fitted_pipe():
    X, y = synthetic(3000, 1)
    pipe = Pipeline([("pre", FunctionTransformer(feature_names_out="one-to-one")),
                     ("clf", lgb.LGBMClassifier(n_estimators=60, random_state=42, verbose=-1))])
    return pipe.fit(X, y)


@pytest.mark.parametrize("method", ["sigmoid", "isotonic"])
def test_calibrator_does_not_refit_model(fitted_pipe, method):
    X_a, y_a = synthetic(1500, 2, shift=0.5)       # kayık bir "A" kümesi
    before = fitted_pipe.predict_proba(X_a)[:, 1].copy()
    cal = calibrate.fit_calibrator(fitted_pipe, X_a, y_a, method)
    # Dondurulmuş model değişmemeli
    assert np.allclose(fitted_pipe.predict_proba(X_a)[:, 1], before)
    assert len(cal.calibrated_classifiers_) == 1
    # Kalibratör kaymayı A'da öğrenmeli: ortalama tahmin gözlenen orana yaklaşmalı
    p_cal = cal.predict_proba(X_a)[:, 1]
    assert abs(p_cal.mean() - y_a.mean()) < abs(before.mean() - y_a.mean())


def test_platt_keeps_ranking(fitted_pipe):
    X_a, y_a = synthetic(1500, 2, shift=0.5)
    X_b, y_b = synthetic(1500, 3, shift=0.5)
    cal = calibrate.fit_calibrator(fitted_pipe, X_a, y_a, "sigmoid")
    raw, p = fitted_pipe.predict_proba(X_b)[:, 1], cal.predict_proba(X_b)[:, 1]
    assert roc_auc(y_b, p) == pytest.approx(roc_auc(y_b, raw), abs=1e-12)


def test_calibrator_uses_only_given_data(fitted_pipe):
    """Aynı A verisiyle iki uydurma aynı sonucu, farklı veriyle farklı sonucu vermeli."""
    X_a, y_a = synthetic(1500, 2, shift=0.5)
    X_o, y_o = synthetic(1500, 9, shift=-0.5)
    X_t, _ = synthetic(200, 4)
    p1 = calibrate.fit_calibrator(fitted_pipe, X_a, y_a, "sigmoid").predict_proba(X_t)[:, 1]
    p2 = calibrate.fit_calibrator(fitted_pipe, X_a, y_a, "sigmoid").predict_proba(X_t)[:, 1]
    p3 = calibrate.fit_calibrator(fitted_pipe, X_o, y_o, "sigmoid").predict_proba(X_t)[:, 1]
    assert np.allclose(p1, p2) and not np.allclose(p1, p3)


def test_select_variant_by_brier_then_log_loss():
    m = {"platt": {"brier": 0.1, "log_loss": 0.40}, "isotonic": {"brier": 0.2, "log_loss": 0.30}}
    assert calibrate.select_variant(m) == "platt"
    m["isotonic"]["brier"] = 0.1
    assert calibrate.select_variant(m) == "isotonic"   # eşitlikte log kayıp


def _backend_style_unwrap(est):
    """backend/app/explain.py::_unwrap ile aynı mantık (arka uç içe aktarılmadan)."""
    for _ in range(10):
        if hasattr(est, "calibrated_classifiers_"):
            est = est.calibrated_classifiers_[0].estimator
        elif type(est).__name__ == "FrozenEstimator":
            est = est.estimator
        else:
            return est
    return est


def test_saved_object_reachable_by_backend(fitted_pipe, tmp_path: Path):
    X_a, y_a = synthetic(1500, 2)
    cal = calibrate.fit_calibrator(fitted_pipe, X_a, y_a, "sigmoid")
    path = tmp_path / "m.joblib"
    joblib.dump(cal, path)
    loaded = joblib.load(path)
    inner = _backend_style_unwrap(loaded)
    assert isinstance(inner, Pipeline)
    assert isinstance(inner.steps[-1][1], lgb.LGBMClassifier)
    assert np.allclose(loaded.predict_proba(X_a)[:, 1], cal.predict_proba(X_a)[:, 1])
    assert calibrate.file_sha256(path) == calibrate.file_sha256(path)


def test_model_input_columns_reads_pipeline():
    """Model kartındaki girdi listesi, modelin ön işleme adımından okunmalı (T5.2: 13 + 20 sütun)."""
    from src.data.leakage import BASE_FEATURE_COLS, BUREAU_FEATURE_COLS
    from src.models.preprocessing import build_preprocessor
    base = Pipeline([("pre", build_preprocessor(scale=False)), ("clf", lgb.LGBMClassifier())])
    bur = Pipeline([("pre", build_preprocessor(scale=False, extra_cols=BUREAU_FEATURE_COLS)),
                    ("clf", lgb.LGBMClassifier())])
    assert calibrate.model_input_columns(base) == list(BASE_FEATURE_COLS)
    assert calibrate.model_input_columns(bur) == [*BASE_FEATURE_COLS, *BUREAU_FEATURE_COLS]
    # Beklenmeyen yapı: temel listeye düşer
    odd = Pipeline([("x", FunctionTransformer())])
    assert calibrate.model_input_columns(odd) == list(BASE_FEATURE_COLS)


@pytest.mark.parametrize("module_name", ["src.models.calibrate", "src.models.train_bureau"])
def test_script_does_not_touch_locked_data(module_name):
    import importlib
    src = Path(importlib.import_module(module_name).__file__).read_text(encoding="utf-8")
    for bad in ("data/locked", "locked", "test_2015"):
        assert bad not in src
