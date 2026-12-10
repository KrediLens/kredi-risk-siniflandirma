"""KrediLens arka uç — API sınamaları (bellek içi SQLite + sahte model)."""
from __future__ import annotations

import pytest

pytest.importorskip("fastapi")  # arka uç bağımlılıkları kurulu değilse (ör. yalnızca model ortamı) atla

from fastapi.testclient import TestClient  # noqa: E402

from backend.app.config import Settings
from backend.app.db import Application, Prediction
from backend.app.main import create_app
from backend.app.model_service import MockModel, ModelService, Thresholds, application_to_frame, risk_group
from backend.app.schemas import LoanApplication

VALID = {
    "loan_amnt": 10000,
    "annual_inc": 60000,
    "dti": 15.5,
    "emp_length": 5,
    "home_ownership": "RENT",
    "purpose": "debt_consolidation",
    "fico_range_low": 690,
    "fico_range_high": 694,
    "open_acc": 10,
    "delinq_2yrs": 0,
    "revol_util": 55.0,
    "inq_last_6mths": 1,
    "earliest_cr_line": "2005-03-01",
    "application_date": "2014-06-01",
}


@pytest.fixture()
def client(tmp_path):
    settings = Settings(
        database_url="sqlite://",
        model_path=tmp_path / "yok.joblib",
        model_card_path=tmp_path / "yok.json",
    )
    with TestClient(create_app(settings)) as c:
        yield c


def test_health(client):
    r = client.get("/health")
    assert r.status_code == 200
    body = r.json()
    assert body["status"] == "ok" and body["database"] == "ok"
    assert body["is_mock_model"] is True
    assert "X-Request-ID" in r.headers


def test_process_time_header_on_success_and_error(client):
    # H7 yük testi sunucu süresini bu başlıktan okur: başarılı ve hatalı yanıtlarda bulunmalı.
    ok = client.post("/predict?save=false", json=VALID)
    bad = client.post("/predict", json={**VALID, "loan_amnt": -5})
    for r in (ok, bad):
        ms = float(r.headers["X-Process-Time-Ms"])
        assert 0 <= ms < 60_000
    assert bad.status_code == 422


def test_predict_ok_and_persisted(client):
    r = client.post("/predict", json=VALID, headers={"X-Request-ID": "test-123"})
    assert r.status_code == 200, r.text
    body = r.json()
    assert 0 <= body["probability_default"] <= 1
    assert body["risk_group"] in {"Düşük", "Orta", "Yüksek"}
    assert body["is_mock_model"] is True
    assert body["thresholds_provisional"] is True
    assert r.headers["X-Request-ID"] == "test-123"

    with client.app.state.session_factory() as db:
        app_row = db.query(Application).one()
        pred_row = db.query(Prediction).one()
    assert app_row.request_id == "test-123"
    assert pred_row.application_id == app_row.id
    assert pred_row.id == body["prediction_id"]


@pytest.mark.parametrize("field", ["grade", "int_rate", "installment", "total_pymnt"])
def test_leaky_fields_rejected(client, field):
    r = client.post("/predict", json={**VALID, field: 1})
    assert r.status_code == 422


@pytest.mark.parametrize("patch", [
    {"loan_amnt": -5},
    {"annual_inc": -1},
    {"fico_range_low": 200},
    {"fico_range_low": 700, "fico_range_high": 690},
    {"home_ownership": "CASTLE"},
    {"purpose": "uzay_yolculugu"},
    {"emp_length": 15},
    {"earliest_cr_line": "2015-01-01"},   # başvuru tarihinden sonra
])
def test_invalid_inputs_rejected(client, patch):
    r = client.post("/predict", json={**VALID, **patch})
    assert r.status_code == 422


def test_missing_optional_fields_ok(client):
    r = client.post("/predict", json={**VALID, "emp_length": None, "revol_util": None})
    assert r.status_code == 200


def test_risk_group_boundaries():
    t = Thresholds(0.1, 0.2, provisional=True)
    assert risk_group(0.05, t) == "Düşük"
    assert risk_group(0.10, t) == "Orta"
    assert risk_group(0.19, t) == "Orta"
    assert risk_group(0.20, t) == "Yüksek"


def test_frame_matches_pipeline_input():
    app = LoanApplication(**VALID)
    X = application_to_frame(app, app.application_date)
    assert list(X.columns)[-1] == "issue_d"
    assert X.loc[0, "emp_length"] == "5 years"
    assert "grade" not in X.columns
    assert X.loc[0, "issue_d"].year == 2014


def test_injected_model_service_used(tmp_path):
    class Const:
        def predict_proba(self, X):
            return [[0.5, 0.5]]

    svc = ModelService(Const(), "sabit-test", False, Thresholds(0.1, 0.2, provisional=False))
    settings = Settings(database_url="sqlite://", model_path=tmp_path / "x", model_card_path=tmp_path / "y")
    with TestClient(create_app(settings, model_service=svc)) as c:
        body = c.post("/predict", json=VALID).json()
    assert body["risk_group"] == "Yüksek"
    assert body["model_version"] == "sabit-test"
    assert body["is_mock_model"] is False


def test_mock_model_output_in_range():
    app = LoanApplication(**VALID)
    p = MockModel().predict_proba(application_to_frame(app, app.application_date))[0][1]
    assert 0 < p < 1


def test_real_preprocessing_pipeline_accepts_api_frame(tmp_path):
    """API'nin ürettiği girdi, Tunahan'ın gerçek ön işleme hattıyla (src/models/preprocessing.py)
    uyumlu mu? Gerçek veri yerine sentetik eğitim verisiyle fit edilir."""
    pytest.importorskip("sklearn")
    import numpy as np
    import pandas as pd
    from sklearn.linear_model import LogisticRegression
    from sklearn.pipeline import Pipeline

    from src.models.preprocessing import build_preprocessor

    rng = np.random.default_rng(42)
    n = 400
    train = pd.DataFrame({
        "loan_amnt": rng.uniform(1000, 35000, n),
        "annual_inc": rng.uniform(20000, 200000, n),
        "dti": rng.uniform(0, 35, n),
        "emp_length": rng.choice(["< 1 year", "3 years", "10+ years", None], n),
        "home_ownership": rng.choice(["RENT", "MORTGAGE", "OWN"], n),
        "purpose": rng.choice(["debt_consolidation", "credit_card", "other"], n),
        "fico_range_low": rng.integers(660, 800, n),
        "open_acc": rng.integers(1, 30, n),
        "delinq_2yrs": rng.integers(0, 3, n),
        "revol_util": rng.uniform(0, 100, n),
        "inq_last_6mths": rng.integers(0, 5, n),
        "earliest_cr_line": pd.to_datetime("1995-01-01") + pd.to_timedelta(rng.integers(0, 5000, n), "D"),
        "issue_d": pd.to_datetime("2012-01-01"),
    })
    train["fico_range_high"] = train["fico_range_low"] + 4
    y = rng.integers(0, 2, n)
    pipe = Pipeline([("pre", build_preprocessor(min_frequency=5)),
                     ("clf", LogisticRegression(random_state=42))]).fit(train, y)

    svc = ModelService(pipe, "sentetik-pipeline", False, Thresholds(0.1, 0.2, provisional=True))
    settings = Settings(database_url="sqlite://", model_path=tmp_path / "x", model_card_path=tmp_path / "y")
    with TestClient(create_app(settings, model_service=svc)) as c:
        for payload in [VALID, {**VALID, "emp_length": None, "revol_util": None, "purpose": "wedding"}]:
            r = c.post("/predict", json=payload)
            assert r.status_code == 200, r.text
            assert 0 <= r.json()["probability_default"] <= 1
