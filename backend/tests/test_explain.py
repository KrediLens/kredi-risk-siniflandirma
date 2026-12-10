"""KrediLens arka uç — SHAP gerekçe servisi sınamaları.

Gerçek model dosyası depoda olmadığı için Tunahan'ın gerçek ön işleme hattı (build_preprocessor)
sentetik veriyle fit edilir; üstüne LightGBM / XGBoost / LR kurulur.
"""
from __future__ import annotations

import math
from datetime import date

import pytest

pytest.importorskip("fastapi")
np = pytest.importorskip("numpy")
pd = pytest.importorskip("pandas")
pytest.importorskip("sklearn")

from fastapi.testclient import TestClient  # noqa: E402
from sklearn.linear_model import LogisticRegression  # noqa: E402
from sklearn.pipeline import Pipeline  # noqa: E402

from backend.app.config import Settings  # noqa: E402
from backend.app.db import Prediction  # noqa: E402
from backend.app.explain import (BASE_GROUP_LABELS, Explainer, build_explainer, display_values,  # noqa: E402
                                 feature_group)
from backend.app.main import create_app  # noqa: E402
from backend.app.model_service import ModelService, Thresholds, application_to_frame  # noqa: E402
from backend.app.schemas import LoanApplication  # noqa: E402
from src.models.preprocessing import build_preprocessor  # noqa: E402

from .test_api import VALID  # noqa: E402

ALL_GROUPS = set(BASE_GROUP_LABELS)   # 13 sütunlu model; büro alanlı model: test_bureau_fields.py


def _synthetic_train(n: int = 600):
    rng = np.random.default_rng(42)
    X = pd.DataFrame({
        "loan_amnt": rng.uniform(1000, 35000, n),
        "annual_inc": rng.uniform(20000, 200000, n),
        "dti": rng.uniform(0, 35, n),
        "emp_length": rng.choice(["< 1 year", "3 years", "10+ years", None], n),
        "home_ownership": rng.choice(["RENT", "MORTGAGE", "OWN"], n),
        "purpose": rng.choice(["debt_consolidation", "credit_card", "other", "wedding"], n),
        "fico_range_low": rng.integers(660, 800, n),
        "open_acc": rng.integers(1, 30, n),
        "delinq_2yrs": rng.integers(0, 3, n),
        "revol_util": rng.uniform(0, 100, n),
        "inq_last_6mths": rng.integers(0, 5, n),
        "earliest_cr_line": pd.to_datetime("1995-01-01") + pd.to_timedelta(rng.integers(0, 5000, n), "D"),
        "issue_d": pd.to_datetime("2012-01-01"),
    })
    X["fico_range_high"] = X["fico_range_low"] + 4
    # Hedef FICO ve dti'ye bağlı olsun ki ağaçlar gerçekten bölünsün
    z = -0.03 * (X["fico_range_low"] - 720) + 0.08 * (X["dti"] - 17) - 1.5
    y = (rng.uniform(size=n) < 1 / (1 + np.exp(-z))).astype(int)
    return X, y


def _fit(clf, scale: bool = False):
    X, y = _synthetic_train()
    return Pipeline([("pre", build_preprocessor(scale=scale, min_frequency=5)), ("clf", clf)]).fit(X, y)


def _app() -> tuple[LoanApplication, pd.DataFrame]:
    app = LoanApplication(**VALID)
    return app, application_to_frame(app, app.application_date)


def _logit(p: float) -> float:
    return math.log(p / (1 - p))


def _client(svc: ModelService, tmp_path) -> TestClient:
    s = Settings(database_url="sqlite://", model_path=tmp_path / "x", model_card_path=tmp_path / "y")
    return TestClient(create_app(s, model_service=svc))


# ---------------------------------------------------------------------------
# Toplanabilirlik: taban + katkılar = modelin log-odds çıktısı
# ---------------------------------------------------------------------------
def test_lightgbm_tree_shap_additive_and_grouped():
    lgb = pytest.importorskip("lightgbm")
    pipe = _fit(lgb.LGBMClassifier(n_estimators=40, random_state=42, verbose=-1))
    app, X = _app()

    ex = build_explainer(pipe)
    assert ex is not None and ex.method == "tree_shap"
    out = ex.explain(X, app, app.application_date)

    total = out["base_value"] + sum(f["contribution"] for f in out["factors"])
    assert total == pytest.approx(_logit(pipe.predict_proba(X)[0, 1]), abs=1e-4)
    # 30 sütun 13 değişken grubuna toplanır; one-hot sütunları ayrı görünmez
    assert {f["feature"] for f in out["factors"]} == ALL_GROUPS
    assert len(out["summary"]) == 3                      # H6: her başvuruda 3 Türkçe gerekçe


def test_xgboost_tree_shap_additive():
    xgb = pytest.importorskip("xgboost")
    pipe = _fit(xgb.XGBClassifier(n_estimators=40, random_state=42, max_depth=3))
    app, X = _app()
    out = build_explainer(pipe).explain(X, app, app.application_date)
    total = out["base_value"] + sum(f["contribution"] for f in out["factors"])
    assert total == pytest.approx(_logit(pipe.predict_proba(X)[0, 1]), abs=1e-4)


def test_logistic_regression_linear_additive():
    pipe = _fit(LogisticRegression(random_state=42, max_iter=1000), scale=True)
    app, X = _app()
    ex = build_explainer(pipe)
    assert ex.method == "linear_logit"
    out = ex.explain(X, app, app.application_date)
    total = out["base_value"] + sum(f["contribution"] for f in out["factors"])
    assert total == pytest.approx(_logit(pipe.predict_proba(X)[0, 1]), abs=1e-6)


def test_calibrated_model_unwrapped_to_tree():
    """T4.3'te kalibratör eklenirse gerekçe içteki ağaç modelinden üretilmeye devam etmeli."""
    lgb = pytest.importorskip("lightgbm")
    from sklearn.calibration import CalibratedClassifierCV

    X, y = _synthetic_train()
    base = Pipeline([("pre", build_preprocessor(scale=False, min_frequency=5)),
                     ("clf", lgb.LGBMClassifier(n_estimators=30, random_state=42, verbose=-1))])
    calibrated = CalibratedClassifierCV(base, method="isotonic", cv=2).fit(X, y)

    ex = build_explainer(calibrated)
    assert ex is not None and ex.method == "tree_shap"
    app, Xa = _app()
    out = ex.explain(Xa, app, app.application_date)
    assert {f["feature"] for f in out["factors"]} == ALL_GROUPS


# ---------------------------------------------------------------------------
# API ile bütünleşme
# ---------------------------------------------------------------------------
def test_predict_returns_and_stores_explanation(tmp_path):
    lgb = pytest.importorskip("lightgbm")
    pipe = _fit(lgb.LGBMClassifier(n_estimators=40, random_state=42, verbose=-1))
    svc = ModelService(pipe, "lgbm-sentetik", False, Thresholds(0.1, 0.2, provisional=True))
    with _client(svc, tmp_path) as c:
        r = c.post("/predict", json=VALID)
        assert r.status_code == 200, r.text
        exp = r.json()["explanation"]
        with c.app.state.session_factory() as db:
            stored = db.query(Prediction).one().explanation
    assert exp["method"] == "tree_shap" and exp["unit"] == "log_odds"
    assert stored == exp
    for f in exp["factors"]:
        assert f["direction"] == ("increases_risk" if f["contribution"] > 0 else "decreases_risk")
    assert all(s.endswith("riski artırıyor.") or s.endswith("riski azaltıyor.") for s in exp["summary"])


def test_mock_model_has_explanation(tmp_path):
    s = Settings(database_url="sqlite://", model_path=tmp_path / "yok.joblib", model_card_path=tmp_path / "y")
    with TestClient(create_app(s)) as c:
        body = c.post("/predict", json=VALID).json()
    exp = body["explanation"]
    assert body["is_mock_model"] is True and exp["method"] == "mock_linear"
    total = exp["base_value"] + sum(f["contribution"] for f in exp["factors"])
    assert total == pytest.approx(_logit(body["probability_default"]), abs=1e-6)
    assert {f["feature"] for f in exp["factors"]} == {"fico", "dti", "revol_util"}


def test_unsupported_model_predicts_without_explanation(tmp_path):
    class Const:
        def predict_proba(self, X):
            return [[0.7, 0.3]]

    svc = ModelService(Const(), "sabit", False, Thresholds(0.1, 0.2, provisional=True))
    assert svc.explainer is None
    with _client(svc, tmp_path) as c:
        r = c.post("/predict", json=VALID)
    assert r.status_code == 200 and r.json()["explanation"] is None


def test_explainer_failure_does_not_break_prediction(tmp_path):
    class Const:
        def predict_proba(self, X):
            return [[0.7, 0.3]]

    def broken(X):
        raise RuntimeError("bozuk")

    svc = ModelService(Const(), "sabit", False, Thresholds(0.1, 0.2, provisional=True),
                       explainer=Explainer(broken, "tree_shap"))
    with _client(svc, tmp_path) as c:
        r = c.post("/predict", json=VALID)
    assert r.status_code == 200
    assert r.json()["explanation"] is None and r.json()["risk_group"] == "Yüksek"


# ---------------------------------------------------------------------------
# Yardımcılar
# ---------------------------------------------------------------------------
@pytest.mark.parametrize("column,group", [
    ("feat_fico_mean", "fico"),
    ("feat_emp_length_missing", "emp_length"),
    ("purpose_wedding", "purpose"),
    ("purpose_infrequent_sklearn", "purpose"),
    ("home_ownership_RENT", "home_ownership"),
    ("yeni_degisken", "yeni_degisken"),   # T5.2'de eklenecek değişkenler kendi adıyla görünür
])
def test_feature_group(column, group):
    assert feature_group(column) == group


def test_display_values_turkish_formatting():
    app = LoanApplication(**{**VALID, "loan_amnt": 12500, "emp_length": 0, "revol_util": None,
                             "earliest_cr_line": "2004-01-01"})
    v = display_values(app, date(2014, 6, 1))
    assert v["loan_amnt"] == "12.500 $"
    assert v["dti"] == "%15,5"
    assert v["emp_length"] == "1 yıldan az"
    assert v["revol_util"] == "bilinmiyor"
    assert v["credit_age"] == "10 yıl 5 ay"
    assert v["fico"] == "690–694"
    assert v["purpose"] == "borç birleştirme" and v["home_ownership"] == "kiracı"
    assert display_values(LoanApplication(**{**VALID, "emp_length": None}), date(2014, 6, 1))["emp_length"] == "bilinmiyor"
    assert display_values(LoanApplication(**{**VALID, "emp_length": 10}), date(2014, 6, 1))["emp_length"] == "10 yıl ve üzeri"


# ---------------------------------------------------------------------------
# Özet: H6 (3 Türkçe gerekçe), boş alanlar özete girmez
# ---------------------------------------------------------------------------
def _fixed_contrib(contribs: dict[str, float], base: float = -2.0):
    """Sütun adları doğrudan grup adı olan sabit katkı fonksiyonu (feature_group bilinmeyen adı aynen döndürür)."""
    def fn(X):
        return list(contribs), np.array(list(contribs.values())), base
    return fn


def test_summary_skips_missing_fields_but_factors_keep_them():
    contribs = {
        "total_bc_limit": 2.0,            # büro alanı boş -> "bilinmiyor"
        "revol_util": 1.8,                # boş -> "bilinmiyor"
        "mths_since_last_delinq": -1.5,   # boş -> "kayıtlı gecikme yok" (bilinen değer)
        "emp_length": 1.2,                # boş -> "bilinmiyor"
        "fico": 0.9,
        "dti": -0.5,
        "purpose": 0.1,
    }
    app = LoanApplication(**{**VALID, "revol_util": None, "emp_length": None})
    out = Explainer(_fixed_contrib(contribs), "tree_shap").explain(None, app, app.application_date)

    assert [f["feature"] for f in out["factors"]] == list(contribs)      # hepsi, |katkı| sırasıyla
    assert sum(f["contribution"] for f in out["factors"]) == pytest.approx(sum(contribs.values()))
    assert len(out["summary"]) == 3
    assert out["summary"][0].endswith("(kayıtlı gecikme yok) riski azaltıyor.")
    assert out["summary"][1].startswith("FICO") and out["summary"][2].startswith("Borç/gelir")
    assert not any("bilinmiyor" in s for s in out["summary"])


def test_summary_skips_zero_contributions():
    app = LoanApplication(**VALID)
    out = Explainer(_fixed_contrib({"fico": 0.4, "dti": 0.0, "purpose": -0.2}), "tree_shap").explain(
        None, app, app.application_date)
    assert len(out["summary"]) == 2                                      # sıfır katkı gerekçe değildir


def test_real_model_gives_three_known_reasons():
    """Gerçek dondurulmuş model varsa (models/artifacts git'e girmez; CI'da atlanır): çeşitli başvurularda
    özet tam 3 cümle, hiçbirinde boş alan yok, cümleler en büyük bilinen katkılardan."""
    from backend.app.config import PROJECT_ROOT
    path = PROJECT_ROOT / "models" / "artifacts" / "lgbm_bureau20_platt.joblib"
    if not path.exists():
        pytest.skip("gerçek model dosyası yok")
    svc = ModelService.from_settings(Settings(database_url="sqlite://", model_path=path))
    cases = [
        VALID,
        {**VALID, "emp_length": None, "revol_util": None},
        {**VALID, "dti": 40, "purpose": "small_business", "fico_range_low": 665, "fico_range_high": 669},
        {**VALID, "total_bc_limit": 25000, "bc_util": 95.0, "acc_open_past_24mths": 9, "mths_since_last_delinq": 6},
    ]
    for payload in cases:
        app = LoanApplication(**payload)
        _, _, exp = svc.predict(app, app.application_date)
        assert exp["method"] == "tree_shap"
        assert len(exp["summary"]) == 3, exp["summary"]
        assert not any("bilinmiyor" in s for s in exp["summary"])
        known = [f for f in exp["factors"] if f["value"] != "bilinmiyor" and f["contribution"] != 0][:3]
        assert [s.split(" (")[0] for s in exp["summary"]] == [f["label"] for f in known]
