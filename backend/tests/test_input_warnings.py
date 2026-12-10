"""KrediLens arka uç — girdi uyarıları (T7.4 tablosu, reports/input_ranges.json) sınamaları."""
from __future__ import annotations

import json
from datetime import date

import pytest

pytest.importorskip("fastapi")

from annotated_types import Ge, Gt, Le  # noqa: E402
from fastapi.testclient import TestClient  # noqa: E402

from backend.app.config import PROJECT_ROOT, Settings  # noqa: E402
from backend.app.input_warnings import DERIVED_FIELDS, InputRanges, credit_age_months  # noqa: E402
from backend.app.main import create_app  # noqa: E402
from backend.app.schemas import LoanApplication  # noqa: E402

from .test_api import VALID  # noqa: E402

TABLE_PATH = PROJECT_ROOT / "reports" / "input_ranges.json"
TABLE = json.loads(TABLE_PATH.read_text(encoding="utf-8"))
NON_NUMERIC = {"home_ownership", "purpose", "earliest_cr_line", "application_date"}


@pytest.fixture()
def client(tmp_path):
    settings = Settings(database_url="sqlite://", model_path=tmp_path / "yok.joblib",
                        model_card_path=tmp_path / "yok.json", input_ranges_path=TABLE_PATH)
    with TestClient(create_app(settings)) as c:
        yield c


def _fields(body):
    return {(w["field"], w["kind"]) for w in body["input_warnings"]}


# ---------------------------------------------------------------------------
# Tablo ile şema uyumu
# ---------------------------------------------------------------------------
def test_table_fields_match_schema():
    schema_numeric = set(LoanApplication.model_fields) - NON_NUMERIC
    table_direct = set(TABLE["numeric"]) - set(DERIVED_FIELDS)
    assert table_direct == schema_numeric
    assert set(DERIVED_FIELDS) <= set(TABLE["numeric"])
    assert set(TABLE["categorical"]) == {"home_ownership", "purpose"}


def test_schema_enums_cover_training_levels():
    """Eğitimde görülen her seviye API'de kabul edilmeli (aksi hâlde uyarı yerine 422 olur)."""
    from backend.app.schemas import HomeOwnership, Purpose
    assert set(TABLE["categorical"]["home_ownership"]["levels"]) <= {e.value for e in HomeOwnership}
    assert set(TABLE["categorical"]["purpose"]["levels"]) <= {e.value for e in Purpose}


@pytest.mark.parametrize("name", sorted(set(TABLE["numeric"]) - set(DERIVED_FIELDS)))
def test_hard_bounds_cover_training_values(name):
    """Katı (422) sınırlar eğitimde görülen hiçbir değeri reddetmemeli: alt sınır <= eğitim min,
    üst sınır >= eğitim max. Uyarı aralığı da katı sınırların içinde kalmalı."""
    spec = TABLE["numeric"][name]
    meta = LoanApplication.model_fields[name].metadata
    lows = [m.ge for m in meta if isinstance(m, Ge)] + [m.gt for m in meta if isinstance(m, Gt)]
    highs = [m.le for m in meta if isinstance(m, Le)]
    assert lows and highs, f"{name}: katı sınır yok"
    assert lows[0] <= spec["min"] and highs[0] >= spec["max"]
    assert lows[0] <= spec["warn_below"] <= spec["warn_above"] <= highs[0]


def test_credit_age_months_matches_model_rule():
    assert credit_age_months(date(2005, 3, 1), date(2014, 6, 1)) == 111
    assert credit_age_months(date(2013, 12, 31), date(2014, 1, 1)) == 1   # gün yok sayılır


# ---------------------------------------------------------------------------
# Denetim kuralı
# ---------------------------------------------------------------------------
RANGES = InputRanges.from_dict(TABLE)


def _check(**patch):
    app = LoanApplication(**{**VALID, **patch})
    return RANGES.check(app, app.application_date)


def test_typical_application_has_no_warnings():
    assert _check() == []


def test_boundaries_are_inclusive():
    r = TABLE["numeric"]["dti"]
    assert _check(dti=r["warn_above"]) == []
    assert [w["kind"] for w in _check(dti=r["warn_above"] + 0.01)] == ["above"]


def test_low_income_warns_income_and_derived_ratio():
    ws = {w["field"]: w for w in _check(annual_inc=4000)}
    assert set(ws) == {"annual_inc", "loan_to_income"}
    w = ws["annual_inc"]
    assert w["kind"] == "below" and w["value"] == 4000
    assert w["warn_below"] == TABLE["numeric"]["annual_inc"]["warn_below"]
    assert "4.000 $" in w["message"] and "10.000 $ – 500.000 $" in w["message"]
    assert ws["loan_to_income"]["kind"] == "above"


def test_young_credit_history_warns():
    ws = _check(earliest_cr_line="2014-01-01")
    assert [(w["field"], w["value"]) for w in ws] == [("credit_age_months", 5)]


@pytest.mark.parametrize("patch, field", [
    ({"purpose": "renewable_energy"}, "purpose"),        # eğitimde < 200 kayıt (infrequent)
    ({"home_ownership": "OTHER"}, "home_ownership"),
])
def test_rare_categories_warn(patch, field):
    ws = _check(**patch)
    assert [(w["field"], w["kind"]) for w in ws] == [(field, "rare_category")]
    assert ws[0]["warn_below"] is None and "çok az" in ws[0]["message"]


def test_unseen_category_warns():
    t = json.loads(json.dumps(TABLE))
    del t["categorical"]["purpose"]["levels"]["wedding"]
    app = LoanApplication(**{**VALID, "purpose": "wedding"})
    ws = InputRanges.from_dict(t).check(app, app.application_date)
    assert ws[0]["field"] == "purpose" and "hiç görülmedi" in ws[0]["message"]


def test_empty_fields_never_warn():
    assert _check(emp_length=None, revol_util=None, total_acc=None, bc_util=None) == []


def test_bureau_field_warns():
    above = TABLE["numeric"]["inq_last_6mths"]["warn_above"]
    assert [w["field"] for w in _check(inq_last_6mths=int(above) + 1, total_acc=500)] == [
        "inq_last_6mths", "total_acc"]


# ---------------------------------------------------------------------------
# API
# ---------------------------------------------------------------------------
def test_predict_returns_warnings_without_rejecting(client):
    r = client.post("/predict", json={**VALID, "dti": 40})
    assert r.status_code == 200, r.text
    body = r.json()
    assert body["input_warnings_checked"] is True
    assert _fields(body) == {("dti", "above")}


def test_predict_without_warnings(client):
    body = client.post("/predict", json=VALID).json()
    assert body["input_warnings"] == [] and body["input_warnings_checked"] is True


def test_unsaved_predict_returns_warnings(client):
    body = client.post("/predict?save=false", json={**VALID, "purpose": "renewable_energy"}).json()
    assert body["saved"] is False
    assert _fields(body) == {("purpose", "rare_category")}


def test_application_detail_returns_warnings(client):
    app_id = client.post("/predict", json={**VALID, "annual_inc": 600000}).json()["application_id"]
    body = client.get(f"/applications/{app_id}").json()
    assert body["input_warnings_checked"] is True
    assert ("annual_inc", "above") in _fields(body)


def test_missing_table_disables_warnings(tmp_path):
    settings = Settings(database_url="sqlite://", model_path=tmp_path / "x", model_card_path=tmp_path / "y",
                        input_ranges_path=tmp_path / "yok.json")
    with TestClient(create_app(settings)) as c:
        r = c.post("/predict", json={**VALID, "dti": 40})
    assert r.status_code == 200
    assert r.json()["input_warnings"] == [] and r.json()["input_warnings_checked"] is False


def test_broken_table_disables_warnings(tmp_path):
    p = tmp_path / "bozuk.json"
    p.write_text('{"numeric": {"dti": {}}}', encoding="utf-8")
    assert InputRanges.load(p) is None
