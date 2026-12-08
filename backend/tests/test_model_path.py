"""KrediLens arka uç — model dosyası yolu ve model kartı eşiklerinin modele ait olduğunun denetimi."""
from __future__ import annotations

import hashlib
import json

import joblib
import pytest

from backend.app.config import Settings
from backend.app.model_service import ModelService

CARD_TH = {"low": 0.1075, "high": 0.2643}


def _write_model(path, payload) -> str:
    """Yüklenebilir bir 'model' dosyası yazar; SHA-256'sını döndürür. Eşik denetimi için tahmin gerekmez."""
    joblib.dump(payload, path)
    return hashlib.sha256(path.read_bytes()).hexdigest()


def _write_card(path, model_sha256: str | None, thresholds=CARD_TH):
    card = {"model_version": "lgbm_bureau20_platt", "model_file": "models/artifacts/lgbm_bureau20_platt.joblib",
            "thresholds": thresholds}
    if model_sha256 is not None:
        card["model_sha256"] = model_sha256
    path.write_text(json.dumps(card), encoding="utf-8")


def _settings(tmp_path, model, card) -> Settings:
    return Settings(database_url="sqlite://", model_path=model, model_card_path=card)


def test_default_model_path_is_frozen_main_model(monkeypatch):
    monkeypatch.delenv("MODEL_PATH", raising=False)
    assert Settings().model_path.name == "lgbm_bureau20_platt.joblib"


def test_model_path_env_override(monkeypatch, tmp_path):
    monkeypatch.setenv("MODEL_PATH", str(tmp_path / "baska.joblib"))
    assert Settings().model_path == tmp_path / "baska.joblib"


def test_card_thresholds_used_when_sha_matches(tmp_path):
    model = tmp_path / "lgbm_bureau20_platt.joblib"
    sha = _write_model(model, {"model": "dondurulmus"})
    card = tmp_path / "model_card.json"
    _write_card(card, sha)
    svc = ModelService.from_settings(_settings(tmp_path, model, card))
    assert not svc.is_mock
    assert svc.thresholds.as_dict() == CARD_TH
    assert svc.thresholds.provisional is False


def test_card_thresholds_rejected_when_sha_mismatch(tmp_path, caplog):
    """MODEL_PATH eski modeli gösteriyorsa karttaki eşikler o modelin olasılıklarına uygulanmamalı."""
    model = tmp_path / "lgbm_unweighted.joblib"
    _write_model(model, {"model": "eski"})
    card = tmp_path / "model_card.json"
    _write_card(card, "0" * 64)
    with caplog.at_level("ERROR", logger="kredilens.model"):
        svc = ModelService.from_settings(_settings(tmp_path, model, card))
    assert svc.thresholds.provisional is True
    assert svc.thresholds.as_dict() != CARD_TH
    assert any("KULLANILMIYOR" in r.getMessage() for r in caplog.records)


def test_card_without_sha_still_used_with_warning(tmp_path, caplog):
    model = tmp_path / "m.joblib"
    _write_model(model, {"model": "x"})
    card = tmp_path / "model_card.json"
    _write_card(card, None)
    with caplog.at_level("WARNING", logger="kredilens.model"):
        svc = ModelService.from_settings(_settings(tmp_path, model, card))
    assert svc.thresholds.as_dict() == CARD_TH and svc.thresholds.provisional is False
    assert any("model_sha256 yok" in r.getMessage() for r in caplog.records)


def test_mock_model_keeps_card_thresholds(tmp_path):
    """Model dosyası yokken (sahte model) davranış değişmedi: karttaki eşikler okunur."""
    card = tmp_path / "model_card.json"
    _write_card(card, "0" * 64)
    svc = ModelService.from_settings(_settings(tmp_path, tmp_path / "yok.joblib", card))
    assert svc.is_mock
    assert svc.thresholds.as_dict() == CARD_TH


@pytest.mark.parametrize("missing", [True, False])
def test_no_card_gives_provisional(tmp_path, missing):
    model = tmp_path / "m.joblib"
    _write_model(model, {"model": "x"})
    card = tmp_path / "model_card.json"
    if not missing:
        card.write_text(json.dumps({"model_sha256": "abc"}), encoding="utf-8")
    svc = ModelService.from_settings(_settings(tmp_path, model, card))
    assert svc.thresholds.provisional is True
