"""KrediLens arka uç — tohum betiği sınamaları (backend/db/seed_demo.py).

    pytest backend/tests/test_seed_demo.py
"""
from __future__ import annotations

import io
from datetime import datetime, timezone

import pytest

pytest.importorskip("fastapi")
from fastapi.testclient import TestClient  # noqa: E402

from backend.app.config import Settings  # noqa: E402
from backend.app.main import create_app  # noqa: E402
from backend.db import seed_demo  # noqa: E402

from .test_api import VALID  # noqa: E402

NOW = datetime(2026, 12, 5, 9, 30, tzinfo=timezone.utc)
TODAY = NOW.date()


def _settings(tmp_path) -> Settings:
    return Settings(database_url=f"sqlite:///{tmp_path / 'tohum.db'}",
                    model_path=tmp_path / "yok.joblib", model_card_path=tmp_path / "yok.json")


def _run(settings, **kw) -> str:
    out = io.StringIO()
    args = {"count": 40, "days": 10, "seed": 7, "now": NOW, **kw}
    assert seed_demo.run(settings, out=out, **args) == 0
    return out.getvalue()


def test_generate_is_deterministic_and_valid():
    a = seed_demo.generate(50, 14, 42, NOW)
    b = seed_demo.generate(50, 14, 42, NOW)
    assert [(x.model_dump(), t) for x, t in a] == [(x.model_dump(), t) for x, t in b]
    assert seed_demo.generate(50, 14, 43, NOW) != a
    times = [t for _, t in a]
    assert times == sorted(times)
    for app, created in a:
        assert 0 <= (TODAY - app.application_date).days < 14
        assert created.date() == app.application_date and created.tzinfo is not None
        assert created <= NOW  # bugüne düşen kayıtlar gelecekte görünmez
        assert app.earliest_cr_line < app.application_date
        assert app.fico_range_low <= app.fico_range_high
    assert any(app.application_date == TODAY for app, _ in seed_demo.generate(200, 3, 1, NOW))
    assert all(t <= NOW for _, t in seed_demo.generate(200, 3, 1, NOW))


def test_generate_bureau_fields_all_or_none_and_consistent():
    from backend.app.schemas import BUREAU_FIELDS

    apps = [app for app, _ in seed_demo.generate(300, 14, 42, NOW)]
    always = [f for f in BUREAU_FIELDS if f not in ("mo_sin_old_il_acct", "mths_since_recent_inq", "mths_since_last_delinq")]
    with_bureau = [a for a in apps if a.total_acc is not None]
    without = [a for a in apps if a.total_acc is None]
    # İki durum da gösterimde bulunur: alanları dolu ve tümü boş başvurular.
    assert len(with_bureau) > 100 and len(without) > 50
    for a in without:
        assert all(getattr(a, f) is None for f in BUREAU_FIELDS)
    for a in with_bureau:
        assert all(getattr(a, f) is not None for f in always)
        assert a.total_acc >= a.open_acc and a.num_tl_op_past_12m <= a.acc_open_past_24mths
        assert a.bc_open_to_buy <= a.total_bc_limit <= a.total_rev_hi_lim <= a.tot_hi_cred_lim
        assert a.revol_bal <= a.total_bal_ex_mort
        if a.delinq_2yrs > 0:       # son 2 yılda gecikme varsa son gecikme 24 aydan yenidir
            assert a.mths_since_last_delinq is not None and a.mths_since_last_delinq < 24
        if a.inq_last_6mths > 0:
            assert a.mths_since_recent_inq is not None and a.mths_since_recent_inq < 6
        assert (a.mo_sin_old_il_acct is None) == (a.num_il_tl == 0)
    # Aynı tohumda diğer alanlar büro eki öncesindeki değerleriyle kalır (ayrı üreteç).
    assert apps[0].model_dump(exclude=set(BUREAU_FIELDS)) == seed_demo.generate(300, 14, 42, NOW)[0][0].model_dump(
        exclude=set(BUREAU_FIELDS))


def test_seed_appears_in_history_and_stats(tmp_path):
    settings = _settings(tmp_path)
    text = _run(settings)
    assert "40 yapay başvuru eklendi" in text and "sahte model" in text

    with TestClient(create_app(settings)) as c:
        listing = c.get("/applications", params={"limit": 200}).json()
        assert listing["total"] == 40
        # Tahminler elle yazılmadı: aynı girdiyi /predict'e kayıtsız gönderince aynı sonuç çıkar.
        item = listing["items"][0]
        detail = c.get(f"/applications/{item['id']}").json()
        again = c.post("/predict", params={"save": "false"}, json=detail["application"]).json()
        assert again["probability_default"] == pytest.approx(detail["prediction"]["probability_default"])
        assert again["risk_group"] == detail["prediction"]["risk_group"]
        assert detail["prediction"]["explanation"] is not None

        stats = c.get("/stats/summary", params={"include_mock": "true"}).json()
        assert stats["total"] == 40 and stats["mock_predictions"] == 40
        days = [d["date"] for d in stats["daily"]]
        assert len(days) > 1 and min(days) >= "2026-11-26" and max(days) <= "2026-12-05"


def test_rerun_does_not_duplicate_and_replace_regenerates(tmp_path):
    settings = _settings(tmp_path)
    _run(settings)
    assert "zaten 40 tohum başvurusu var" in _run(settings)
    text = _run(settings, replace=True, count=15)
    assert "40 eski tohum başvurusu silindi" in text and "15 yapay başvuru eklendi" in text
    with TestClient(create_app(settings)) as c:
        assert c.get("/applications").json()["total"] == 15


def test_clear_removes_only_seed_rows(tmp_path):
    settings = _settings(tmp_path)
    with TestClient(create_app(settings)) as c:
        user_id = c.post("/predict", json=VALID).json()["application_id"]
    _run(settings)
    assert "40 tohum başvurusu silindi" in _run(settings, clear=True)
    with TestClient(create_app(settings)) as c:
        listing = c.get("/applications").json()
        assert listing["total"] == 1 and listing["items"][0]["id"] == user_id
        assert c.get(f"/applications/{user_id}").json()["prediction"] is not None
        assert c.get("/stats/summary", params={"include_mock": "true"}).json()["total"] == 1


def test_cli_rejects_bad_arguments():
    for argv in (["--count", "0"], ["--days", "0"], ["--replace", "--clear"]):
        with pytest.raises(SystemExit) as e:
            seed_demo.main(argv)
        assert e.value.code == 2
