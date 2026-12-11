"""KrediLens arka uç — GET /models/test-results sınamaları."""
from __future__ import annotations

import csv
import json
import shutil

import pytest

pytest.importorskip("fastapi")

from fastapi.testclient import TestClient  # noqa: E402

from backend.app.config import PROJECT_ROOT, Settings  # noqa: E402
from backend.app.main import create_app  # noqa: E402

REAL_DIR = PROJECT_ROOT / "reports" / "test"
REAL_RESULTS = REAL_DIR / "test_results.json"
TABLES = ("t04_grade_compare.csv", "t06_risk_groups.csv", "t07_quarters.csv")

needs_real = pytest.mark.skipif(not REAL_RESULTS.is_file(), reason="reports/test/test_results.json yok")


def _client(tmp_path, results_path) -> TestClient:
    s = Settings(database_url="sqlite://", model_path=tmp_path / "yok.joblib",
                 model_card_path=tmp_path / "yok.json", metrics_path=tmp_path / "yok_metrics.json",
                 test_results_path=results_path)
    return TestClient(create_app(s))


def _rows(name: str) -> list[dict]:
    with (REAL_DIR / name).open(encoding="utf-8", newline="") as f:
        return list(csv.DictReader(f))


def _copy(tmp_path, tables=TABLES, **override):
    """Gerçek sonuç dosyasını (isteğe göre alan değiştirerek) ve seçilen tabloları geçici klasöre kopyalar."""
    d = json.loads(REAL_RESULTS.read_text(encoding="utf-8"))
    d.update(override)
    out = tmp_path / "test"
    out.mkdir()
    (out / "test_results.json").write_text(json.dumps(d, ensure_ascii=False), encoding="utf-8")
    for t in tables:
        shutil.copy(REAL_DIR / t, out / t)
    return out / "test_results.json"


@needs_real
def test_real_results_served_unchanged(tmp_path):
    src = json.loads(REAL_RESULTS.read_text(encoding="utf-8"))
    h = src["hypotheses"]
    with _client(tmp_path, REAL_RESULTS) as c:
        r = c.get("/models/test-results")
    assert r.status_code == 200
    body = r.json()
    assert body["source"] == "reports/test/test_results.json"
    assert body["tables"] == [f"reports/test/{t}" for t in TABLES]
    assert body["n"] == src["n_eval"]
    assert body["model"] == {"version": src["model"]["version"], "sha256": src["model"]["sha256"]}
    assert body["frozen"]["thresholds"] == src["frozen"]["thresholds"]
    assert body["frozen"]["lgd"] == src["frozen"]["lgd"]["frozen"]
    assert body["freeze_verified"] is src["freeze_verify"]["matches"]

    hb = body["hypotheses"]
    assert hb["H2"] == h["H2"]
    assert hb["H3"] == {"roc_auc": h["H3"]["roc_auc"], "ci_low": h["H3"]["ci"][0], "ci_high": h["H3"]["ci"][1],
                        "target": h["H3"]["target"], "met": h["H3"]["met"]}
    assert hb["H5"]["ratio"] == h["H5"]["ratio"] and hb["H5"]["met"] is h["H5"]["met"]
    assert [hb["H5"]["ci_low"], hb["H5"]["ci_high"]] == h["H5"]["ci"]
    assert hb["H4"]["supported"] is h["H4"]["supported"]
    assert hb["H4"]["delong"]["p_one_sided"] == h["H4"]["delong"]["p_one_sided_greater"]
    assert hb["H8"]["model_minus_accept_all"]["diff"] == h["H8"]["model_minus_accept_all_assumed_per_1000"]
    assert hb["H8"]["model_minus_grade"]["ci_low"] == h["H8"]["bootstrap"]["model_minus_grade_assumed"]["ci_low"]
    assert body["calibration"] == h["calibration"]
    assert body["reported_metrics"] == h["reported_metrics"]

    # H4 eşli örneklem aralıkları t04 tablosundan, sayı değişmeden
    t04 = {row["metric"]: row for row in _rows("t04_grade_compare.csv")}
    for key, metric in (("roc_auc_diff", "roc_auc"), ("net_profit_diff_per_1000", "net_profit"), ("ks_diff", "ks")):
        for f in ("diff", "ci_low", "ci_high"):
            assert hb["H4"][key][f] == float(t04[metric][f])


@needs_real
def test_risk_groups_and_quarters_from_tables(tmp_path):
    with _client(tmp_path, REAL_RESULTS) as c:
        body = c.get("/models/test-results").json()
    t06 = _rows("t06_risk_groups.csv")
    assert [g["group"] for g in body["risk_groups"]] == ["Düşük", "Orta", "Yüksek"]
    by_group = {row["group"]: row for row in t06}
    for g in body["risk_groups"]:
        assert g["n"] == int(by_group[g["group"]]["n"])
        assert g["observed_default_rate"] == float(by_group[g["group"]]["observed_default_rate"])
    t07 = _rows("t07_quarters.csv")
    assert [q["quarter"] for q in body["quarters"]] == [row["quarter"] for row in t07]
    assert all(q["roc_auc"] == float(row["roc_auc"]) for q, row in zip(body["quarters"], t07))
    assert all(isinstance(q["n"], int) for q in body["quarters"])


@needs_real
def test_model_match_flag_with_mock_model(tmp_path):
    with _client(tmp_path, REAL_RESULTS) as c:
        body = c.get("/models/test-results").json()
    assert body["active_model_version"] == "mock-0"
    assert body["model_matches_active"] is False


@needs_real
@pytest.mark.parametrize("override", [{"mode": "dry_run"}, {"test_set_opened": False}])
def test_not_test_mode_is_refused(tmp_path, override):
    path = _copy(tmp_path, **override)
    with _client(tmp_path, path) as c:
        r = c.get("/models/test-results")
    assert r.status_code == 503
    body = r.json()
    assert "test kipinde değil" in body["detail"] and body["request_id"]


def test_missing_file_is_503(tmp_path):
    with _client(tmp_path, tmp_path / "yok" / "test_results.json") as c:
        r = c.get("/models/test-results")
    assert r.status_code == 503
    assert r.json()["detail"].startswith("Test sonuçları dosyası bulunamadı")


def test_unreadable_file_is_503(tmp_path):
    bad = tmp_path / "test_results.json"
    bad.write_text("{bozuk", encoding="utf-8")
    with _client(tmp_path, bad) as c:
        r = c.get("/models/test-results")
    assert r.status_code == 503
    assert r.json()["detail"].startswith("Test sonuçları dosyası okunamadı")


@needs_real
def test_missing_tables_give_nulls(tmp_path):
    path = _copy(tmp_path, tables=())
    with _client(tmp_path, path) as c:
        body = c.get("/models/test-results").json()
    assert body["tables"] == []
    assert body["risk_groups"] is None and body["quarters"] is None
    assert body["hypotheses"]["H4"]["roc_auc_diff"] is None
    assert body["hypotheses"]["H4"]["supported"] is True   # karar json'dan gelir


@needs_real
def test_default_path_is_real_file_and_metrics_still_refuses_it(tmp_path):
    assert Settings().test_results_path == REAL_RESULTS
    s = Settings(database_url="sqlite://", model_path=tmp_path / "yok.joblib",
                 model_card_path=tmp_path / "yok.json", metrics_path=REAL_RESULTS)
    with TestClient(create_app(s)) as c:
        assert c.get("/models/metrics").status_code == 503   # doğrulama uç noktası test sonucunu sunmaz
        assert c.get("/models/test-results").status_code == 200
