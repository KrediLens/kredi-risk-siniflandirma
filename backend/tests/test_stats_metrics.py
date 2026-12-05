"""KrediLens arka uç — /stats/summary ve /models/metrics sınamaları."""
from __future__ import annotations

import json
from datetime import date, datetime, timezone

import pytest

pytest.importorskip("fastapi")

from fastapi.testclient import TestClient  # noqa: E402

from backend.app.config import PROJECT_ROOT, Settings  # noqa: E402
from backend.app.db import Application, Prediction  # noqa: E402
from backend.app.main import create_app  # noqa: E402

from .test_api import VALID  # noqa: E402

REAL_METRICS = PROJECT_ROOT / "reports" / "gbm_metrics.json"


def _client(tmp_path, metrics_path=None) -> TestClient:
    s = Settings(database_url="sqlite://", model_path=tmp_path / "yok.joblib",
                 model_card_path=tmp_path / "yok.json",
                 metrics_path=metrics_path or tmp_path / "yok_metrics.json")
    return TestClient(create_app(s))


def _seed(c: TestClient, rows):
    """rows: (gün, risk_grubu, olasılık, model_sürümü, sahte_mi)."""
    with c.app.state.session_factory() as db:
        for day, group, p, version, mock in rows:
            app = Application(
                **{k: v for k, v in VALID.items() if k not in {"earliest_cr_line", "application_date"}},
                earliest_cr_line=date(2005, 3, 1), application_date=day,
            )
            db.add(Prediction(application=app, probability_default=p, risk_group=group,
                              model_version=version, is_mock_model=mock, thresholds={"low": .1, "high": .2},
                              created_at=datetime(day.year, day.month, day.day, 12, tzinfo=timezone.utc)))
        db.commit()


ROWS = [
    (date(2026, 12, 1), "Düşük", 0.05, "lgbm_unweighted", False),
    (date(2026, 12, 1), "Yüksek", 0.30, "lgbm_unweighted", False),
    (date(2026, 12, 2), "Orta", 0.15, "lgbm_unweighted", False),
    (date(2026, 12, 2), "Düşük", 0.07, "lgbm_unweighted", False),
    (date(2026, 12, 3), "Yüksek", 0.40, "mock-0", True),
]


# ---------------------------------------------------------------------------
# /stats/summary
# ---------------------------------------------------------------------------
def test_stats_empty_database(tmp_path):
    with _client(tmp_path) as c:
        body = c.get("/stats/summary").json()
    assert body["total"] == 0 and body["mean_probability"] is None
    assert [g["risk_group"] for g in body["groups"]] == ["Düşük", "Orta", "Yüksek"]
    assert all(g["count"] == 0 and g["share"] == 0 for g in body["groups"])
    assert body["daily"] == []


def test_stats_counts_shares_and_means(tmp_path):
    with _client(tmp_path) as c:
        _seed(c, ROWS)
        body = c.get("/stats/summary").json()
    assert body["total"] == 5 and body["mock_predictions"] == 1
    g = {x["risk_group"]: x for x in body["groups"]}
    assert g["Düşük"]["count"] == 2 and g["Düşük"]["share"] == pytest.approx(0.4)
    assert g["Düşük"]["mean_probability"] == pytest.approx(0.06)
    assert g["Yüksek"]["mean_probability"] == pytest.approx(0.35)
    assert sum(x["share"] for x in body["groups"]) == pytest.approx(1.0)
    assert body["mean_probability"] == pytest.approx((0.05 + 0.30 + 0.15 + 0.07 + 0.40) / 5)
    assert body["by_model_version"] == {"lgbm_unweighted": 4, "mock-0": 1}

    daily = {d["date"]: d for d in body["daily"]}
    assert list(daily) == ["2026-12-01", "2026-12-02", "2026-12-03"]
    assert daily["2026-12-01"]["counts"] == {"Düşük": 1, "Orta": 0, "Yüksek": 1}
    assert daily["2026-12-02"]["total"] == 2


def test_stats_filters(tmp_path):
    with _client(tmp_path) as c:
        _seed(c, ROWS)
        assert c.get("/stats/summary", params={"include_mock": False}).json()["total"] == 4
        assert c.get("/stats/summary", params={"model_version": "mock-0"}).json()["total"] == 1
        # bitiş günü dahil
        r = c.get("/stats/summary", params={"start": "2026-12-02", "end": "2026-12-02"}).json()
        assert r["total"] == 2 and [d["date"] for d in r["daily"]] == ["2026-12-02"]
        assert c.get("/stats/summary", params={"start": "2026-12-03"}).json()["total"] == 1
        assert c.get("/stats/summary", params={"start": "2026-12-05", "end": "2026-12-01"}).status_code == 422


def test_stats_reflects_predict_calls(tmp_path):
    with _client(tmp_path) as c:
        for _ in range(3):
            assert c.post("/predict", json=VALID).status_code == 200
        body = c.get("/stats/summary").json()
    assert body["total"] == 3 and body["mock_predictions"] == 3
    assert sum(g["count"] for g in body["groups"]) == 3


# ---------------------------------------------------------------------------
# /models/metrics
# ---------------------------------------------------------------------------
def test_metrics_from_real_report_file(tmp_path):
    """Depodaki gerçek reports/gbm_metrics.json dosyası sayılar değiştirilmeden sunulur."""
    src = json.loads(REAL_METRICS.read_text(encoding="utf-8"))
    with _client(tmp_path, metrics_path=REAL_METRICS) as c:
        body = c.get("/models/metrics").json()

    assert body["source"] == "reports/gbm_metrics.json"
    assert body["evaluation_set"] == "valid_B" and body["test_set_opened"] is False
    assert {m["name"] for m in body["models"]} == set(src["metrics"])
    by_name = {m["name"]: m for m in body["models"]}
    for name, sets in src["metrics"].items():
        assert by_name[name]["metrics"]["valid_B"]["roc_auc"] == sets["valid_B"]["roc_auc"]
    # doğrulama B ROC-AUC'ye göre büyükten küçüğe sıralı
    aucs = [m["metrics"]["valid_B"]["roc_auc"] for m in body["models"]]
    assert aucs == sorted(aucs, reverse=True)
    assert body["main_model_candidate"]["name"] == src["main_model_candidate"]["name"]
    # API'de sahte model yüklü -> hiçbir model etkin değil
    assert body["active_model_version"] == "mock-0"
    assert not any(m["is_active"] for m in body["models"])


def test_metrics_gbm_file_has_no_new_fields(tmp_path):
    """T4.1 dosyasında yeni alanlar boş kalır; eski yanıt aynen durur."""
    with _client(tmp_path, metrics_path=REAL_METRICS) as c:
        body = c.get("/models/metrics").json()
    assert body["main_model"] is None
    assert all(m["diff_vs_main"] is None and m["n_input_columns"] is None for m in body["models"])


@pytest.mark.parametrize("fname", ["tuned_metrics.json", "bureau_metrics.json"])
def test_metrics_from_later_report_files(tmp_path, fname):
    """T5.1 ve T5.2 dosyaları: ana model "main_model" altından okunur, sayılar değiştirilmez."""
    path = PROJECT_ROOT / "reports" / fname
    src = json.loads(path.read_text(encoding="utf-8"))
    with _client(tmp_path, metrics_path=path) as c:
        r = c.get("/models/metrics")
    assert r.status_code == 200
    body = r.json()

    assert body["source"] == f"reports/{fname}" and body["test_set_opened"] is False
    by_name = {m["name"]: m for m in body["models"]}
    assert set(by_name) == set(src["metrics"])
    for name, sets in src["metrics"].items():
        assert by_name[name]["metrics"]["valid_B"]["roc_auc"] == sets["valid_B"]["roc_auc"]
        assert by_name[name]["diff_vs_main"] == src["valid_B_paired_diff_vs_current_main"].get(name)
        assert by_name[name]["source_task"] == src["models"][name].get("source")
        assert by_name[name]["n_input_columns"] == src["models"][name].get("n_input_columns")
    assert body["main_model_candidate"] is None
    assert body["main_model"]["name"] == src["main_model"]["selected"]
    assert body["main_model"]["previous"] == src["main_model"]["current"]
    assert body["main_model"]["changed"] == src["main_model"]["changed"]
    assert body["main_model"]["name"] in by_name


@pytest.mark.parametrize("names, version, expected", [
    (["lr", "lgbm_bureau20"], "lgbm_bureau20", "lgbm_bureau20"),           # tam eşleşme
    (["lr", "lgbm_bureau20"], "lgbm_bureau20_platt", "lgbm_bureau20"),     # kalibre sürüm temel modele bağlanır
    (["lgbm", "lgbm_bureau20"], "lgbm_bureau20_platt", "lgbm_bureau20"),   # en uzun uyan ad
    (["lr", "lgbm_bureau20"], "lgbm_bureau200", None),                     # ad yalnızca "_" sınırında eşleşir
    (["lr", "lgbm_bureau20"], "mock-0", None),
    (["lr", "lgbm_bureau20"], None, None),
])
def test_metrics_active_model_matching(names, version, expected):
    from backend.app.metrics import MetricsStore

    assert MetricsStore._active_name(names, version) == expected


def test_default_metrics_path_is_served(tmp_path, monkeypatch):
    """Varsayılan METRICS_PATH depoda bulunan bir dosyayı gösterir ve uç nokta onu sunar."""
    monkeypatch.delenv("METRICS_PATH", raising=False)
    default = Settings().metrics_path
    assert default == PROJECT_ROOT / "reports" / "bureau_metrics.json" and default.is_file()
    with _client(tmp_path, metrics_path=default) as c:
        body = c.get("/models/metrics").json()
    assert body["source"] == "reports/bureau_metrics.json" and body["main_model"]["name"] == "lgbm_bureau20"


def test_metrics_missing_file_returns_503(tmp_path):
    with _client(tmp_path) as c:
        r = c.get("/models/metrics")
    assert r.status_code == 503 and "bulunamadı" in r.json()["detail"]


def test_metrics_refuses_test_set_results(tmp_path):
    p = tmp_path / "m.json"
    p.write_text(json.dumps({"data": {"test_set_opened": True}, "metrics": {}}), encoding="utf-8")
    with _client(tmp_path, metrics_path=p) as c:
        assert c.get("/models/metrics").status_code == 503


def test_metrics_reloads_when_file_changes(tmp_path):
    import os

    p = tmp_path / "m.json"
    def write(auc, mtime):
        p.write_text(json.dumps({"data": {}, "metrics": {"lr": {"valid_B": {"roc_auc": auc}}}}),
                     encoding="utf-8")
        os.utime(p, (mtime, mtime))

    write(0.60, 1_000_000)
    with _client(tmp_path, metrics_path=p) as c:
        assert c.get("/models/metrics").json()["models"][0]["metrics"]["valid_B"]["roc_auc"] == 0.60
        write(0.65, 2_000_000)
        assert c.get("/models/metrics").json()["models"][0]["metrics"]["valid_B"]["roc_auc"] == 0.65
