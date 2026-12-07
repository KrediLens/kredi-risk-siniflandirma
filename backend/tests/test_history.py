"""KrediLens arka uç — başvuru geçmişi ve kayıtsız tahmin kipi sınamaları (bellek içi SQLite + sahte model)."""
from __future__ import annotations

from datetime import datetime, timedelta, timezone

import pytest

pytest.importorskip("fastapi")

from fastapi.testclient import TestClient  # noqa: E402

from backend.app.config import Settings
from backend.app.db import Application, Prediction
from backend.app.main import create_app
from backend.app.model_service import ModelService, Thresholds
from backend.app.schemas import BUREAU_FIELDS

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


def _settings(tmp_path) -> Settings:
    return Settings(database_url="sqlite://", model_path=tmp_path / "yok.joblib", model_card_path=tmp_path / "yok.json")


@pytest.fixture()
def client(tmp_path):
    with TestClient(create_app(_settings(tmp_path))) as c:
        yield c


def _counts(client) -> tuple[int, int]:
    with client.app.state.session_factory() as db:
        return db.query(Application).count(), db.query(Prediction).count()


# ---------------------------------------------------------------------------
# Kayıtsız tahmin kipi
# ---------------------------------------------------------------------------
def test_predict_saves_by_default_and_returns_ids(client):
    body = client.post("/predict", json=VALID).json()
    assert body["saved"] is True
    assert isinstance(body["prediction_id"], int) and isinstance(body["application_id"], int)
    assert _counts(client) == (1, 1)


def test_predict_without_save_writes_nothing(client):
    r = client.post("/predict?save=false", json=VALID)
    assert r.status_code == 200, r.text
    body = r.json()
    assert body["saved"] is False
    assert body["prediction_id"] is None and body["application_id"] is None
    assert 0 <= body["probability_default"] <= 1
    assert body["explanation"] is not None
    assert "X-Request-ID" in r.headers
    assert _counts(client) == (0, 0)


def test_unsaved_prediction_equals_saved_one(client):
    saved = client.post("/predict", json=VALID).json()
    unsaved = client.post("/predict?save=false", json=VALID).json()
    for key in ("probability_default", "risk_group", "model_version", "is_mock_model", "thresholds",
                "thresholds_provisional", "explanation"):
        assert unsaved[key] == saved[key], key


def test_unsaved_predictions_do_not_reach_history_or_stats(client):
    client.post("/predict", json=VALID)
    for fico in (640, 700, 760):
        client.post("/predict?save=false", json={**VALID, "fico_range_low": fico, "fico_range_high": fico})
    assert client.get("/applications").json()["total"] == 1
    assert client.get("/stats/summary").json()["total"] == 1


def test_unsaved_mode_still_validates_input(client):
    assert client.post("/predict?save=false", json={**VALID, "fico_range_low": 200}).status_code == 422
    assert client.post("/predict?save=false", json={**VALID, "grade": "A"}).status_code == 422
    assert client.post("/predict?save=belki", json=VALID).status_code == 422
    assert _counts(client) == (0, 0)


# ---------------------------------------------------------------------------
# GET /applications
# ---------------------------------------------------------------------------
def test_applications_empty(client):
    body = client.get("/applications").json()
    assert body == {"total": 0, "limit": 50, "offset": 0, "items": []}


def test_applications_newest_first_with_latest_prediction(client):
    ids = [client.post("/predict", json={**VALID, "loan_amnt": 1000 * (i + 1)}).json()["application_id"]
           for i in range(3)]
    # Sıra kayıt zamanına göredir; zamanlar aynı milisaniyeye düşmesin diye açıkça ayrılır.
    with client.app.state.session_factory() as db:
        base = datetime(2026, 1, 1, 12, 0, tzinfo=timezone.utc)
        for i, app_id in enumerate(ids):
            db.get(Application, app_id).created_at = base + timedelta(minutes=i)
        db.commit()

    body = client.get("/applications").json()
    assert body["total"] == 3
    assert [item["id"] for item in body["items"]] == ids[::-1]
    first = body["items"][0]
    assert first["loan_amnt"] == 3000
    assert first["purpose"] == "debt_consolidation"
    assert first["prediction"]["risk_group"] in {"Düşük", "Orta", "Yüksek"}
    assert first["prediction"]["is_mock_model"] is True
    # Saat dilimi her zaman belirtilir (SQLite saat dilimsiz saklasa da).
    assert datetime.fromisoformat(first["created_at"]).utcoffset() == timedelta(0)
    assert datetime.fromisoformat(first["prediction"]["created_at"]).utcoffset() == timedelta(0)


def test_applications_pagination(client):
    for i in range(5):
        client.post("/predict", json={**VALID, "loan_amnt": 1000 + i})
    all_ids = [i["id"] for i in client.get("/applications").json()["items"]]

    page = client.get("/applications", params={"limit": 2, "offset": 1}).json()
    assert (page["total"], page["limit"], page["offset"]) == (5, 2, 1)
    assert [i["id"] for i in page["items"]] == all_ids[1:3]
    assert client.get("/applications", params={"offset": 99}).json()["items"] == []


@pytest.mark.parametrize("params", [{"limit": 0}, {"limit": 201}, {"offset": -1}, {"limit": "çok"}])
def test_applications_invalid_paging_rejected(client, params):
    assert client.get("/applications", params=params).status_code == 422


def test_applications_uses_latest_of_several_predictions(client):
    app_id = client.post("/predict", json=VALID).json()["application_id"]
    with client.app.state.session_factory() as db:
        db.add(Prediction(application_id=app_id, probability_default=0.9, risk_group="Yüksek",
                          model_version="sonraki-model", is_mock_model=False,
                          thresholds={"low": 0.1, "high": 0.2}, explanation=None))
        db.commit()
    item = client.get("/applications").json()["items"][0]
    assert item["prediction"]["model_version"] == "sonraki-model"
    assert item["prediction"]["probability_default"] == 0.9
    detail = client.get(f"/applications/{app_id}").json()
    assert detail["prediction"]["model_version"] == "sonraki-model"


def test_application_without_prediction_is_listed(client):
    with client.app.state.session_factory() as db:
        row = Application(**{k: v for k, v in VALID.items() if k not in {"earliest_cr_line", "application_date"}},
                          earliest_cr_line=datetime(2005, 3, 1).date(), application_date=datetime(2014, 6, 1).date())
        db.add(row)
        db.commit()
        app_id = row.id
    assert client.get("/applications").json()["items"][0]["prediction"] is None
    assert client.get(f"/applications/{app_id}").json()["prediction"] is None


# ---------------------------------------------------------------------------
# GET /applications/{id}
# ---------------------------------------------------------------------------
def test_application_detail_matches_prediction_response(client):
    r = client.post("/predict", json=VALID, headers={"X-Request-ID": "gecmis-1"})
    predicted = r.json()
    detail = client.get(f"/applications/{predicted['application_id']}").json()

    assert detail["id"] == predicted["application_id"]
    assert detail["request_id"] == "gecmis-1"
    # Gönderilen alanlar aynen döner; gönderilmeyen 20 kredi raporu alanı boş döner.
    assert {k: v for k, v in detail["application"].items() if k not in BUREAU_FIELDS} == VALID
    assert all(detail["application"][f] is None for f in BUREAU_FIELDS)
    pred = detail["prediction"]
    assert pred["prediction_id"] == predicted["prediction_id"]
    for key in ("probability_default", "risk_group", "model_version", "is_mock_model", "thresholds", "explanation"):
        assert pred[key] == predicted[key], key
    # Aynı model ve aynı eşiklerle üretildiği için geçicilik bilgisi yüklü modelden alınır.
    assert pred["thresholds_provisional"] is True


def test_application_detail_keeps_optional_inputs_empty(client):
    app_id = client.post("/predict", json={**VALID, "emp_length": None, "revol_util": None}).json()["application_id"]
    stored = client.get(f"/applications/{app_id}").json()["application"]
    assert stored["emp_length"] is None and stored["revol_util"] is None


def test_application_detail_not_found_and_bad_id(client):
    r = client.get("/applications/999")
    assert r.status_code == 404
    assert r.json()["detail"] == "Başvuru bulunamadı"
    assert client.get("/applications/abc").status_code == 422


def test_provisional_unknown_when_model_or_thresholds_differ(tmp_path):
    """Geçicilik bilgisi kayıtla saklanmaz: kayıt başka model ya da eşiklerle üretildiyse 'bilinmiyor' döner."""
    class Const:
        def predict_proba(self, X):
            return [[0.85, 0.15]]

    svc = ModelService(Const(), "sabit-test", False, Thresholds(0.1, 0.2, provisional=False))
    with TestClient(create_app(_settings(tmp_path), model_service=svc)) as c:
        app_id = c.post("/predict", json=VALID).json()["application_id"]
        assert c.get(f"/applications/{app_id}").json()["prediction"]["thresholds_provisional"] is False

        with c.app.state.session_factory() as db:
            pred = db.query(Prediction).one()
            pred.thresholds = {"low": 0.05, "high": 0.30}
            db.commit()
        assert c.get(f"/applications/{app_id}").json()["prediction"]["thresholds_provisional"] is None

        with c.app.state.session_factory() as db:
            pred = db.query(Prediction).one()
            pred.thresholds = {"low": 0.1, "high": 0.2}
            pred.model_version = "eski-model"
            db.commit()
        assert c.get(f"/applications/{app_id}").json()["prediction"]["thresholds_provisional"] is None


def test_unreadable_stored_explanation_does_not_break_detail(client):
    app_id = client.post("/predict", json=VALID).json()["application_id"]
    with client.app.state.session_factory() as db:
        pred = db.query(Prediction).one()
        pred.explanation = {"eski": "biçim"}
        db.commit()
    r = client.get(f"/applications/{app_id}")
    assert r.status_code == 200
    assert r.json()["prediction"]["explanation"] is None
    assert r.json()["prediction"]["probability_default"] > 0
