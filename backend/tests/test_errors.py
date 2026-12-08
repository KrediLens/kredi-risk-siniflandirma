"""KrediLens arka uç — tek biçimli hata yanıtları: her hata {"detail", "request_id"} gövdesiyle döner."""
from __future__ import annotations

import logging

import pytest
from fastapi.testclient import TestClient

from backend.app.config import Settings
from backend.app.main import create_app
from backend.app.model_service import ModelService, Thresholds

VALID = {
    "loan_amnt": 10000, "annual_inc": 60000, "dti": 15.5, "emp_length": 5, "home_ownership": "RENT",
    "purpose": "debt_consolidation", "fico_range_low": 690, "fico_range_high": 694, "open_acc": 10,
    "delinq_2yrs": 0, "revol_util": 55.0, "inq_last_6mths": 1, "earliest_cr_line": "2005-03-01",
    "application_date": "2014-06-01",
}


def _settings(tmp_path) -> Settings:
    return Settings(database_url="sqlite://", model_path=tmp_path / "yok.joblib",
                    model_card_path=tmp_path / "yok.json", metrics_path=tmp_path / "yok_metrics.json")


@pytest.fixture()
def client(tmp_path):
    with TestClient(create_app(_settings(tmp_path))) as c:
        yield c


def _assert_uniform(r, status: int):
    assert r.status_code == status, r.text
    body = r.json()
    assert set(body) == {"detail", "request_id"}
    assert body["request_id"] and body["request_id"] == r.headers["X-Request-ID"]
    return body


def test_validation_error_is_uniform_and_keeps_field_list(client):
    r = client.post("/predict", json={**VALID, "fico_range_low": 900})
    body = _assert_uniform(r, 422)
    # Ön yüz (fieldErrorsFrom) alan adını loc'tan, iletiyi msg'den okur; biçim korunmalı
    assert isinstance(body["detail"], list) and body["detail"]
    err = body["detail"][0]
    assert err["loc"] == ["body", "fico_range_low"] and err["msg"]
    # Gönderilen değer yanıtta geri yansıtılmaz
    assert "input" not in err and "ctx" not in err


def test_given_request_id_is_echoed_in_body(client):
    r = client.post("/predict", json={**VALID, "dti": -1}, headers={"X-Request-ID": "istek-42"})
    body = _assert_uniform(r, 422)
    assert body["request_id"] == "istek-42"


def test_leakage_field_rejected_uniformly(client):
    r = client.post("/predict", json={**VALID, "int_rate": 12.5})
    body = _assert_uniform(r, 422)
    assert any(e["loc"][-1] == "int_rate" for e in body["detail"])


def test_earliest_cr_line_after_application_date_is_field_error(client):
    r = client.post("/predict", json={**VALID, "earliest_cr_line": "2015-01-01"})
    body = _assert_uniform(r, 422)
    assert body["detail"] == [{"loc": ["body", "earliest_cr_line"], "msg": "Başvuru tarihinden sonra olamaz.",
                               "type": "value_error"}]


def test_query_validation_error_is_uniform(client):
    body = _assert_uniform(client.get("/applications?limit=0"), 422)
    assert body["detail"][0]["loc"] == ["query", "limit"]


def test_stats_bad_range_is_uniform(client):
    body = _assert_uniform(client.get("/stats/summary?start=2026-12-08&end=2026-12-01"), 422)
    assert body["detail"] == "start, end'den sonra olamaz"


def test_application_not_found_is_uniform(client):
    body = _assert_uniform(client.get("/applications/999999"), 404)
    assert body["detail"] == "Başvuru bulunamadı"


def test_unknown_path_is_uniform(client):
    _assert_uniform(client.get("/boyle-bir-yol-yok"), 404)


def test_method_not_allowed_is_uniform(client):
    r = client.get("/predict")
    _assert_uniform(r, 405)
    assert "POST" in r.headers.get("allow", "")


def test_metrics_unavailable_is_uniform(client):
    body = _assert_uniform(client.get("/models/metrics"), 503)
    assert isinstance(body["detail"], str) and body["detail"]


class _Exploding:
    def predict_proba(self, X):
        raise RuntimeError("model patladı")


def test_unexpected_error_is_uniform_and_hides_internals(tmp_path, caplog):
    svc = ModelService(_Exploding(), "patlayan", False, Thresholds(0.1, 0.2, True), auto_explainer=False)
    with TestClient(create_app(_settings(tmp_path), model_service=svc)) as c:
        with caplog.at_level(logging.ERROR, logger="kredilens.api"):
            r = c.post("/predict", json=VALID, headers={"X-Request-ID": "patla-1"})
    body = _assert_uniform(r, 500)
    assert body == {"detail": "Sunucu hatası", "request_id": "patla-1"}
    assert "patladı" not in r.text                                   # iç hata ayrıntısı yanıta sızmaz
    logged = [rec for rec in caplog.records if "patla-1" in rec.getMessage()]
    assert len(logged) == 1 and logged[0].exc_info                   # yığın iziyle, bir kez


def test_client_errors_logged_with_request_id(client, caplog):
    with caplog.at_level(logging.WARNING, logger="kredilens.api"):
        client.get("/applications/999999", headers={"X-Request-ID": "gunluk-7"})
    msgs = [rec.getMessage() for rec in caplog.records if rec.levelno == logging.WARNING]
    assert any("request_id=gunluk-7" in m and "status=404" in m for m in msgs)


def test_success_responses_unchanged(client):
    r = client.post("/predict", json=VALID)
    assert r.status_code == 200 and "request_id" not in r.json() and "detail" not in r.json()
