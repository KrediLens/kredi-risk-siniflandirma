"""KrediLens arka uç — koşut istekler (SQLite dosyası).

Yerel geliştirmede DATABASE_URL bir SQLite dosyasını gösterdiğinde arka uç aynı anda gelen istekleri
hatasız karşılamalıdır. Önceden tek bağlantı bütün iş parçacıklarınca paylaşılıyordu (StaticPool) ve
koşut isteklerin bir kısmı 500 dönüyordu.

    pytest backend/tests/test_concurrency.py
"""
from __future__ import annotations

from concurrent.futures import ThreadPoolExecutor

import pytest

pytest.importorskip("fastapi")
from fastapi.testclient import TestClient  # noqa: E402
from sqlalchemy.pool import StaticPool  # noqa: E402

from backend.app.config import Settings  # noqa: E402
from backend.app.db import make_engine  # noqa: E402
from backend.app.main import create_app  # noqa: E402

from .test_api import VALID  # noqa: E402

N_REQUESTS = 120
N_WORKERS = 12


def test_concurrent_requests_on_sqlite_file(tmp_path):
    settings = Settings(database_url=f"sqlite:///{tmp_path / 'kosut.db'}",
                        model_path=tmp_path / "yok.joblib", model_card_path=tmp_path / "yok.json")
    with TestClient(create_app(settings), raise_server_exceptions=False) as c:
        def call(i: int) -> int:
            # Yazma ve okuma karışık: gerçek kullanımda form gönderimi, geçmiş ve panel aynı anda istenir.
            if i % 3 == 0:
                return c.post("/predict", json=VALID).status_code
            if i % 3 == 1:
                return c.get("/applications").status_code
            return c.get("/stats/summary").status_code

        with ThreadPoolExecutor(max_workers=N_WORKERS) as pool:
            codes = list(pool.map(call, range(N_REQUESTS)))

        assert codes.count(200) == N_REQUESTS, {code: codes.count(code) for code in set(codes)}
        # Yazılan her tahmin kaydedilmiş olmalı: kayıp ya da çift kayıt yok.
        assert c.get("/applications").json()["total"] == N_REQUESTS // 3


def test_pool_choice_by_sqlite_kind(tmp_path):
    """Bellek içi SQLite tek bağlantıyı paylaşmak zorundadır; dosya tabanlı olan paylaşmaz."""
    for url in ("sqlite://", "sqlite:///:memory:"):
        assert isinstance(make_engine(url).pool, StaticPool)
    assert not isinstance(make_engine(f"sqlite:///{tmp_path / 'a.db'}").pool, StaticPool)
