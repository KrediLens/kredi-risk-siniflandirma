"""KrediLens arka uç — gerekçedeki taban olasılık (base_probability) sınamaları.

Sonuç sayfasındaki şelale grafiği ara olasılıkları taban olasılık, son olasılık ve log-odds katkılarından
hesaplar. Bu yalnızca kalibrasyon log-odds'ta doğrusal olduğunda (Platt ya da kalibrasyonsuz) doğrudur;
sınamalar hem değeri hem de doğrusal olmayan kalibrasyonda alanın boş döndüğünü denetler.
"""
from __future__ import annotations

import math

import pytest

pytest.importorskip("fastapi")
pytest.importorskip("sklearn")

from fastapi.testclient import TestClient  # noqa: E402

from backend.app.config import Settings  # noqa: E402
from backend.app.db import Prediction  # noqa: E402
from backend.app.main import create_app  # noqa: E402
from backend.app.model_service import ModelService, Thresholds  # noqa: E402

from .test_api import VALID  # noqa: E402
from .test_explain import _app, _fit, _synthetic_train  # noqa: E402


def _sigmoid(z: float) -> float:
    return 1 / (1 + math.exp(-z))


def _platt_model():
    lgb = pytest.importorskip("lightgbm")
    from sklearn.calibration import CalibratedClassifierCV
    from sklearn.frozen import FrozenEstimator

    X, y = _synthetic_train()
    base = _fit(lgb.LGBMClassifier(n_estimators=40, random_state=42, verbose=-1))
    return CalibratedClassifierCV(FrozenEstimator(base), method="sigmoid").fit(X, y)


def _client(svc: ModelService, tmp_path) -> TestClient:
    s = Settings(database_url="sqlite://", model_path=tmp_path / "x", model_card_path=tmp_path / "y")
    return TestClient(create_app(s, model_service=svc))


def test_platt_base_and_contributions_reproduce_probability():
    """Taban + katkılar, Platt dönüşümünden geçince modelin olasılığını verir."""
    model = _platt_model()
    svc = ModelService(model, "platt-sentetik", False, Thresholds(0.1, 0.2, provisional=True))
    app, X = _app()
    p, _, exp = svc.predict(app, app.application_date)
    total = exp["base_value"] + sum(f["contribution"] for f in exp["factors"])
    # Katkılar 6 basamağa yuvarlandığı için tolerans 1e-5
    assert svc.margin_to_probability(total) == pytest.approx(p, abs=1e-5)
    assert exp["base_probability"] == pytest.approx(svc.margin_to_probability(exp["base_value"]), abs=1e-6)
    assert 0 < exp["base_probability"] < 1


def test_uncalibrated_model_uses_logistic():
    lgb = pytest.importorskip("lightgbm")
    pipe = _fit(lgb.LGBMClassifier(n_estimators=40, random_state=42, verbose=-1))
    svc = ModelService(pipe, "lgbm-sentetik", False, Thresholds(0.1, 0.2, provisional=True))
    app, _ = _app()
    p, _, exp = svc.predict(app, app.application_date)
    assert exp["base_probability"] == pytest.approx(_sigmoid(exp["base_value"]), abs=1e-6)
    total = exp["base_value"] + sum(f["contribution"] for f in exp["factors"])
    assert _sigmoid(total) == pytest.approx(p, abs=1e-5)


@pytest.mark.parametrize("method, cv", [("isotonic", None), ("sigmoid", 2)])
def test_nonlinear_or_multi_fold_calibration_gives_none(method, cv):
    """İzotonik ya da çok katlı kalibrasyonda log-odds doğrusal değildir; alan boş kalır, tahmin bozulmaz."""
    lgb = pytest.importorskip("lightgbm")
    from sklearn.calibration import CalibratedClassifierCV
    from sklearn.frozen import FrozenEstimator

    X, y = _synthetic_train()
    base = _fit(lgb.LGBMClassifier(n_estimators=30, random_state=42, verbose=-1))
    est = FrozenEstimator(base) if cv is None else base
    kwargs = {} if cv is None else {"cv": cv}
    model = CalibratedClassifierCV(est, method=method, **kwargs).fit(X, y)
    svc = ModelService(model, "kal-sentetik", False, Thresholds(0.1, 0.2, provisional=True))
    app, _ = _app()
    p, _, exp = svc.predict(app, app.application_date)
    assert 0 <= p <= 1  # izotonik çıktı 0 ya da 1 olabilir
    assert exp is not None and exp["base_probability"] is None


def test_mock_model_api_returns_base_probability(tmp_path):
    s = Settings(database_url="sqlite://", model_path=tmp_path / "yok.joblib", model_card_path=tmp_path / "y")
    with TestClient(create_app(s)) as c:
        exp = c.post("/predict", json=VALID).json()["explanation"]
    assert exp["base_probability"] == pytest.approx(_sigmoid(exp["base_value"]), abs=1e-6)


def test_detail_adds_base_probability_to_old_records(tmp_path):
    """Alan eklenmeden önce kaydedilmiş gerekçelere, kaydı üreten model yüklüyse taban olasılık eklenir;
    başka bir modelin kaydına eklenmez (o modelin kalibrasyonu bilinmez)."""
    model = _platt_model()
    svc = ModelService(model, "platt-sentetik", False, Thresholds(0.1, 0.2, provisional=True))
    with _client(svc, tmp_path) as c:
        first = c.post("/predict", json=VALID).json()
        second = c.post("/predict", json=VALID).json()
        with c.app.state.session_factory() as db:
            for pred in db.query(Prediction).all():
                pred.explanation = {k: v for k, v in pred.explanation.items() if k != "base_probability"}
            db.query(Prediction).filter_by(id=second["prediction_id"]).one().model_version = "baska-model"
            db.commit()
        same = c.get(f"/applications/{first['application_id']}").json()["prediction"]["explanation"]
        other = c.get(f"/applications/{second['application_id']}").json()["prediction"]["explanation"]
    assert same["base_probability"] == pytest.approx(first["explanation"]["base_probability"], abs=1e-6)
    assert other["base_probability"] is None
