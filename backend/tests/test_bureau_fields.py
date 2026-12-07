"""KrediLens arka uç — 20 kredi raporu (büro) alanının sınamaları (T5.2'nin arka uç kısmı).

Gerçek model dosyası depoda olmadığı için Tunahan'ın gerçek ön işleme hattı (build_preprocessor, extra_cols)
sentetik veriyle fit edilir; üstüne LightGBM kurulur. Gerçek lgbm_bureau20_platt.joblib ile deneme, dosya
geldiğinde ayrıca yapılmalıdır.
"""
from __future__ import annotations

import json
import math
from datetime import date
from pathlib import Path

import pytest

pytest.importorskip("fastapi")
np = pytest.importorskip("numpy")
pd = pytest.importorskip("pandas")
pytest.importorskip("sklearn")

from fastapi.testclient import TestClient  # noqa: E402
from sklearn.pipeline import Pipeline  # noqa: E402
from sqlalchemy import inspect, text  # noqa: E402

from backend.app import model_service  # noqa: E402
from backend.app.config import PROJECT_ROOT, Settings  # noqa: E402
from backend.app.db import Application, add_missing_columns, init_db, make_engine  # noqa: E402
from backend.app.explain import (BASE_GROUP_LABELS, BUREAU_LABELS, BUREAU_MONEY, BUREAU_MONTHS,  # noqa: E402
                                 BUREAU_PERCENT, build_explainer, display_values, feature_group)
from backend.app.main import create_app  # noqa: E402
from backend.app.model_service import ModelService, Thresholds, application_to_frame  # noqa: E402
from backend.app.schemas import BUREAU_FIELDS, LoanApplication, StoredApplication  # noqa: E402
from src.data import leakage  # noqa: E402
from src.models.preprocessing import build_preprocessor  # noqa: E402

from .test_api import VALID  # noqa: E402
from .test_explain import _synthetic_train  # noqa: E402

BUREAU = {
    "acc_open_past_24mths": 4, "bc_open_to_buy": 8500.0, "mths_since_recent_bc": 14, "total_bc_limit": 21000.0,
    "revol_bal": 12500.0, "bc_util": 58.5, "avg_cur_bal": 9400.0, "mo_sin_old_il_acct": 120,
    "tot_hi_cred_lim": 185000.0, "mths_since_recent_inq": 5, "mo_sin_old_rev_tl_op": 180,
    "num_tl_op_past_12m": 2, "total_acc": 24, "num_il_tl": 7, "mo_sin_rcnt_tl": 6, "total_rev_hi_lim": 32000.0,
    "total_bal_ex_mort": 41000.0, "total_il_high_credit_limit": 38000.0, "percent_bc_gt_75": 33.3,
    "mths_since_last_delinq": 30,
}
FULL = {**VALID, **BUREAU}
# Eğitimde eksik değeri olan sütunlar (bunlar için eksiklik göstergesi üretilir)
WITH_MISSING = ["mths_since_last_delinq", "mths_since_recent_inq", "mo_sin_old_il_acct"]


def _bureau_train(n: int = 600):
    X, y = _synthetic_train(n)
    rng = np.random.default_rng(7)
    for col in leakage.BUREAU_FEATURE_COLS:
        X[col] = rng.uniform(0, 100, n)
    for col in WITH_MISSING:
        X.loc[rng.uniform(size=n) < 0.3, col] = np.nan
    # Hedef iki büro alanına da bağlı olsun ki ağaçlar bu sütunlarda bölünsün
    z = 0.03 * (X["bc_util"] - 50) + 1.0 * X["mths_since_last_delinq"].isna() - 0.5
    y = ((y == 1) | (rng.uniform(size=n) < 1 / (1 + np.exp(-z)) * 0.5)).astype(int)
    return X, y


def _bureau_pipeline():
    lgb = pytest.importorskip("lightgbm")
    X, y = _bureau_train()
    pre = build_preprocessor(scale=False, min_frequency=5, extra_cols=leakage.BUREAU_FEATURE_COLS)
    return Pipeline([("pre", pre), ("clf", lgb.LGBMClassifier(n_estimators=40, random_state=42, verbose=-1))]).fit(X, y)


def _client(svc: ModelService, tmp_path) -> TestClient:
    s = Settings(database_url="sqlite://", model_path=tmp_path / "x", model_card_path=tmp_path / "y")
    return TestClient(create_app(s, model_service=svc))


# ---------------------------------------------------------------------------
# Alan listeleri Tunahan'ın tanımlarıyla aynı mı
# ---------------------------------------------------------------------------
def test_column_lists_match_model_side():
    assert list(BUREAU_FIELDS) == leakage.BUREAU_FEATURE_COLS
    assert model_service.BASE_FEATURE_COLS == leakage.BASE_FEATURE_COLS
    assert model_service.FEATURE_COLS == leakage.FEATURE_COLS
    assert len(model_service.FEATURE_COLS) == 33


def test_fields_and_labels_match_feature_decision():
    decision = json.loads((PROJECT_ROOT / "reports" / "features" / "feature_decision.json").read_text("utf-8"))
    assert list(BUREAU_FIELDS) == decision["selected_columns"]
    for col, text_ in decision["column_descriptions"].items():
        assert BUREAU_LABELS[col] == text_.split(" (eksik")[0], col
    assert set(BUREAU_LABELS) == set(BUREAU_FIELDS)
    assert not set(BUREAU_LABELS) & set(BASE_GROUP_LABELS)
    assert (BUREAU_MONEY | BUREAU_PERCENT | BUREAU_MONTHS) <= set(BUREAU_FIELDS)


def test_db_and_stored_schema_have_all_fields():
    assert set(BUREAU_FIELDS) <= {c.name for c in Application.__table__.columns}
    assert all(Application.__table__.columns[f].nullable for f in BUREAU_FIELDS)
    assert set(BUREAU_FIELDS) <= set(StoredApplication.model_fields)


# ---------------------------------------------------------------------------
# Şema: isteğe bağlı, boş -> None, anlamsız değer reddedilir
# ---------------------------------------------------------------------------
def test_bureau_fields_optional_and_default_none():
    app = LoanApplication(**VALID)
    assert all(getattr(app, f) is None for f in BUREAU_FIELDS)
    app = LoanApplication(**{**VALID, "bc_util": None, "total_acc": 12})
    assert app.bc_util is None and app.total_acc == 12


@pytest.mark.parametrize("field,value", [
    ("bc_util", -1), ("revol_bal", -0.01), ("total_acc", -3), ("percent_bc_gt_75", 100.5),
    ("mths_since_last_delinq", -1), ("num_il_tl", 2.5), ("avg_cur_bal", "çok"),
])
def test_bureau_invalid_values_rejected(field, value):
    with pytest.raises(Exception):
        LoanApplication(**{**VALID, field: value})


def test_leakage_and_unknown_fields_still_rejected(tmp_path):
    svc = ModelService(model_service.MockModel(), "mock-0", True, Thresholds(0.1, 0.2, provisional=True))
    with _client(svc, tmp_path) as c:
        for extra in ("grade", "int_rate", "pub_rec", "tot_cur_bal"):   # son ikisi seçilmeyen büro adayları
            assert c.post("/predict", json={**FULL, extra: 1}).status_code == 422, extra
        assert c.post("/predict", json={**FULL, "bc_util": -5}).status_code == 422


# ---------------------------------------------------------------------------
# Modele giden satır
# ---------------------------------------------------------------------------
def test_frame_has_33_columns_and_nan_for_empty():
    app = LoanApplication(**{**FULL, "mths_since_last_delinq": None, "bc_util": None})
    X = application_to_frame(app, app.application_date)
    assert list(X.columns) == [*leakage.FEATURE_COLS, "issue_d"]
    assert X.loc[0, "revol_bal"] == 12500.0 and X.loc[0, "total_acc"] == 24.0
    assert math.isnan(X.loc[0, "mths_since_last_delinq"]) and math.isnan(X.loc[0, "bc_util"])
    assert all(pd.api.types.is_float_dtype(X[c]) for c in leakage.BUREAU_FEATURE_COLS)

    empty = application_to_frame(LoanApplication(**VALID), date(2014, 6, 1))
    assert empty[leakage.BUREAU_FEATURE_COLS].isna().all().all()
    assert all(pd.api.types.is_float_dtype(empty[c]) for c in leakage.BUREAU_FEATURE_COLS)


def test_real_bureau_pipeline_accepts_api_frame(tmp_path):
    """Tunahan'ın 33 sütunlu hattı API'nin ürettiği satırı kabul ediyor mu (dolu, kısmen boş, tamamen boş)."""
    pipe = _bureau_pipeline()
    assert model_service.FEATURE_COLS + ["issue_d"] == pipe.named_steps["pre"].named_steps["derive"].required_columns()
    svc = ModelService(pipe, "lgbm-buro-sentetik", False, Thresholds(0.1, 0.2, provisional=True))
    probs = []
    with _client(svc, tmp_path) as c:
        for payload in [FULL, {**FULL, "mths_since_last_delinq": None, "bc_util": None}, VALID]:
            r = c.post("/predict", json=payload)
            assert r.status_code == 200, r.text
            probs.append(r.json()["probability_default"])
            assert 0 <= probs[-1] <= 1
            # API'nin döndürdüğü olasılık, hattın aynı satır için verdiğiyle aynı
            app = LoanApplication(**payload)
            direct = pipe.predict_proba(application_to_frame(app, app.application_date))[0, 1]
            assert probs[-1] == pytest.approx(float(direct))
    assert len(set(probs)) > 1      # büro alanları sonucu gerçekten etkiliyor


def test_old_13_column_model_ignores_bureau_fields(tmp_path):
    """13 sütunlu eski model dosyaları (ör. lgbm_unweighted) büro alanları gönderilse de aynı sonucu verir."""
    lgb = pytest.importorskip("lightgbm")
    X, y = _synthetic_train()
    pipe = Pipeline([("pre", build_preprocessor(scale=False, min_frequency=5)),
                     ("clf", lgb.LGBMClassifier(n_estimators=40, random_state=42, verbose=-1))]).fit(X, y)
    svc = ModelService(pipe, "lgbm-13", False, Thresholds(0.1, 0.2, provisional=True))
    with _client(svc, tmp_path) as c:
        a, b = c.post("/predict", json=VALID).json(), c.post("/predict", json=FULL).json()
    assert a["probability_default"] == b["probability_default"]
    assert {f["feature"] for f in b["explanation"]["factors"]} == set(BASE_GROUP_LABELS)


# ---------------------------------------------------------------------------
# Gerekçe
# ---------------------------------------------------------------------------
def test_explanation_groups_bureau_fields_and_missing_indicators():
    pipe = _bureau_pipeline()
    out_cols = [str(c) for c in pipe.named_steps["pre"].get_feature_names_out()]
    indicators = [c for c in out_cols if c.startswith("missingindicator_")]
    assert sorted(indicators) == sorted(f"missingindicator_{c}" for c in WITH_MISSING)

    app = LoanApplication(**{**FULL, "mths_since_last_delinq": None})
    X = application_to_frame(app, app.application_date)
    out = build_explainer(pipe).explain(X, app, app.application_date)

    # ~50 sütun 33 gruba toplanır: 13 temel grup + 20 büro alanı; gösterge sütunları ayrı görünmez
    groups = {f["feature"] for f in out["factors"]}
    assert groups == set(BASE_GROUP_LABELS) | set(BUREAU_FIELDS)
    assert not [g for g in groups if g.startswith("missingindicator_")]
    total = out["base_value"] + sum(f["contribution"] for f in out["factors"])
    logit = lambda p: math.log(p / (1 - p))  # noqa: E731
    assert total == pytest.approx(logit(pipe.predict_proba(X)[0, 1]), abs=1e-4)

    by = {f["feature"]: f for f in out["factors"]}
    assert by["bc_util"]["label"] == "Kredi kartı kullanım oranı" and by["bc_util"]["value"] == "%58,5"
    assert by["mths_since_last_delinq"]["value"] == "kayıtlı gecikme yok"
    assert all(f["label"] and f["value"] for f in out["factors"])


@pytest.mark.parametrize("column,group", [
    ("bc_util", "bc_util"),
    ("missingindicator_mths_since_last_delinq", "mths_since_last_delinq"),
    ("missingindicator_avg_cur_bal", "avg_cur_bal"),
])
def test_feature_group_bureau(column, group):
    assert feature_group(column) == group


def test_display_values_bureau_formatting():
    v = display_values(LoanApplication(**FULL), date(2014, 6, 1))
    assert v["revol_bal"] == "12.500 $" and v["tot_hi_cred_lim"] == "185.000 $"
    assert v["bc_util"] == "%58,5" and v["percent_bc_gt_75"] == "%33,3"
    assert v["mths_since_last_delinq"] == "30 ay" and v["mo_sin_old_il_acct"] == "120 ay"
    assert v["total_acc"] == "24" and v["acc_open_past_24mths"] == "4"

    empty = display_values(LoanApplication(**VALID), date(2014, 6, 1))
    assert empty["mths_since_last_delinq"] == "kayıtlı gecikme yok"
    assert all(empty[f] == "bilinmiyor" for f in BUREAU_FIELDS if f != "mths_since_last_delinq")


# ---------------------------------------------------------------------------
# Kayıt ve geri okuma
# ---------------------------------------------------------------------------
def test_bureau_fields_stored_and_returned(tmp_path):
    svc = ModelService(model_service.MockModel(), "mock-0", True, Thresholds(0.1, 0.2, provisional=True))
    partial = {**FULL, "mths_since_last_delinq": None, "bc_util": None}
    with _client(svc, tmp_path) as c:
        full_id = c.post("/predict", json=FULL).json()["application_id"]
        part_id = c.post("/predict", json=partial).json()["application_id"]
        assert c.get(f"/applications/{full_id}").json()["application"] == FULL
        assert c.get(f"/applications/{part_id}").json()["application"] == partial
        with c.app.state.session_factory() as db:
            row = db.get(Application, part_id)
            assert row.total_acc == 24 and row.revol_bal == 12500.0
            assert row.mths_since_last_delinq is None and row.bc_util is None
        # Kayıtsız kip büro alanlarıyla da çalışır ve hiçbir şey yazmaz
        assert c.post("/predict?save=false", json=FULL).json()["saved"] is False
        assert c.get("/applications").json()["total"] == 2


# ---------------------------------------------------------------------------
# Var olan veritabanına sütun ekleme
# ---------------------------------------------------------------------------
OLD_APPLICATIONS = """
CREATE TABLE applications (
    id INTEGER PRIMARY KEY AUTOINCREMENT, created_at DATETIME NOT NULL, request_id VARCHAR(64),
    loan_amnt FLOAT NOT NULL, annual_inc FLOAT NOT NULL, dti FLOAT NOT NULL, emp_length INTEGER,
    home_ownership VARCHAR(16) NOT NULL, purpose VARCHAR(32) NOT NULL, fico_range_low INTEGER NOT NULL,
    fico_range_high INTEGER NOT NULL, open_acc INTEGER NOT NULL, delinq_2yrs INTEGER NOT NULL, revol_util FLOAT,
    inq_last_6mths INTEGER NOT NULL, earliest_cr_line DATE NOT NULL, application_date DATE NOT NULL
)"""
OLD_ROW = """
INSERT INTO applications (created_at, loan_amnt, annual_inc, dti, emp_length, home_ownership, purpose,
    fico_range_low, fico_range_high, open_acc, delinq_2yrs, revol_util, inq_last_6mths, earliest_cr_line,
    application_date)
VALUES ('2026-12-01 10:00:00', 9000, 50000, 12.5, 3, 'RENT', 'car', 700, 704, 8, 0, 40.0, 1,
    '2004-01-01', '2026-12-01')"""


def test_existing_database_gets_bureau_columns(tmp_path):
    """Büro alanlarından önce oluşturulmuş veritabanı: sütunlar eklenir, eski kayıt bozulmaz, yenisi yazılır."""
    url = f"sqlite:///{tmp_path / 'eski.db'}"
    engine = make_engine(url)
    with engine.begin() as conn:
        conn.execute(text(OLD_APPLICATIONS))
        conn.execute(text(OLD_ROW))
    assert "bc_util" not in {c["name"] for c in inspect(engine).get_columns("applications")}
    engine.dispose()

    svc = ModelService(model_service.MockModel(), "mock-0", True, Thresholds(0.1, 0.2, provisional=True))
    s = Settings(database_url=url, model_path=tmp_path / "x", model_card_path=tmp_path / "y")
    with TestClient(create_app(s, model_service=svc)) as c:
        cols = {col["name"] for col in inspect(c.app.state.engine).get_columns("applications")}
        assert set(BUREAU_FIELDS) <= cols

        old = c.get("/applications/1").json()
        assert old["application"]["loan_amnt"] == 9000 and old["application"]["purpose"] == "car"
        assert all(old["application"][f] is None for f in BUREAU_FIELDS)

        new_id = c.post("/predict", json=FULL).json()["application_id"]
        assert c.get(f"/applications/{new_id}").json()["application"] == FULL
        assert c.get("/applications").json()["total"] == 2

        # İkinci çağrı hiçbir şey eklemez (her açılışta güvenle çalışır)
        assert add_missing_columns(c.app.state.engine) == []


def test_missing_required_column_is_not_added_silently(tmp_path):
    engine = make_engine(f"sqlite:///{tmp_path / 'bozuk.db'}")
    with engine.begin() as conn:
        conn.execute(text("CREATE TABLE applications (id INTEGER PRIMARY KEY, created_at DATETIME NOT NULL)"))
    with pytest.raises(RuntimeError, match="zorunlu sütun eksik"):
        init_db(engine)
    engine.dispose()
