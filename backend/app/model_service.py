"""KrediLens arka uç — model servisi.

Gerçek model: Tunahan'ın kaydettiği scikit-learn Pipeline'ı (ön işleme + sınıflandırıcı, tek .joblib).
Pipeline ham FEATURE_COLS + issue_d alır; canlı başvuruda issue_d yerine başvuru tarihi verilir
(src/models/preprocessing.py notu).

Modele her zaman 33 ham sütun (13 temel + 20 kredi raporu alanı) verilir. Hangilerini kullanacağı model
dosyasının içinde yazılıdır (FeatureDeriver.extra_cols): 13 sütunlu eski modeller büro sütunlarını yok sayar,
lgbm_bureau20 hepsini kullanır. Boş bırakılan büro alanı eksik değer (NaN) olarak gider; doldurma ve eksiklik
göstergesi ön işleme hattının işidir.

Model dosyası yoksa (models/artifacts/ git'e girmez) ve ALLOW_MOCK_MODEL=1 ise SAHTE bir model kullanılır.
Sahte modelin çıktısı anlamsızdır; yalnızca API'nin uçtan uca çalışmasını sağlar ve yanıtta
is_mock_model=true olarak işaretlenir.
"""
from __future__ import annotations

import hashlib
import json
import logging
import math
import sys
from dataclasses import dataclass
from pathlib import Path
from typing import Protocol

import pandas as pd

from .config import PROJECT_ROOT, Settings
from .explain import Explainer, build_explainer
from .schemas import BUREAU_FIELDS, LoanApplication

log = logging.getLogger("kredilens.model")

# Pipeline'ın beklediği sütunlar (src/data/leakage.py BASE_FEATURE_COLS + BUREAU_FEATURE_COLS + issue_d).
# Listelerin src/ ile aynı kaldığı backend/tests/test_bureau_fields.py içinde denetlenir.
BASE_FEATURE_COLS = [
    "loan_amnt", "annual_inc", "dti", "emp_length", "home_ownership", "purpose",
    "fico_range_low", "fico_range_high", "open_acc", "delinq_2yrs", "revol_util",
    "inq_last_6mths", "earliest_cr_line",
]
BUREAU_FEATURE_COLS = list(BUREAU_FIELDS)
FEATURE_COLS = [*BASE_FEATURE_COLS, *BUREAU_FEATURE_COLS]
DATE_COL = "issue_d"


class _Predictor(Protocol):
    def predict_proba(self, X: pd.DataFrame): ...


def _emp_length_text(years: int | None) -> str | None:
    """Ham veri biçimine çevirir: 0 -> '< 1 year', 10 -> '10+ years'."""
    if years is None:
        return None
    if years == 0:
        return "< 1 year"
    if years >= 10:
        return "10+ years"
    return f"{years} year" if years == 1 else f"{years} years"


def application_to_frame(app: LoanApplication, application_date) -> pd.DataFrame:
    """Pydantic girdisini Pipeline'ın beklediği ham biçimde tek satırlık DataFrame'e çevirir."""
    row = {
        "loan_amnt": app.loan_amnt,
        "annual_inc": app.annual_inc,
        "dti": app.dti,
        "emp_length": _emp_length_text(app.emp_length),
        "home_ownership": app.home_ownership.value,
        "purpose": app.purpose.value,
        "fico_range_low": app.fico_range_low,
        "fico_range_high": app.fico_range_high,
        "open_acc": app.open_acc,
        "delinq_2yrs": app.delinq_2yrs,
        "revol_util": app.revol_util,
        "inq_last_6mths": app.inq_last_6mths,
        "earliest_cr_line": pd.Timestamp(app.earliest_cr_line),
        DATE_COL: pd.Timestamp(application_date),
    }
    for col in BUREAU_FEATURE_COLS:               # boş alan -> NaN (sütun her durumda sayısal kalır)
        value = getattr(app, col)
        row[col] = float("nan") if value is None else float(value)
    return pd.DataFrame([row], columns=[*FEATURE_COLS, DATE_COL])


class MockModel:
    """SAHTE model: FICO, borç/gelir ve döner kullanımdan basit bir lojistik puan. Eğitilmemiştir.
    Ön yüz geliştirmesi gerekçe biçimini görebilsin diye kendi (log-odds) katkılarını da verir."""

    version = "mock-0"
    BASE = -2.0

    @staticmethod
    def _terms(r) -> dict[str, float]:
        fico = (float(r["fico_range_low"]) + float(r["fico_range_high"])) / 2
        util = 50.0 if pd.isna(r["revol_util"]) else float(r["revol_util"])
        return {
            "feat_fico_mean": -0.02 * (fico - 700),
            "dti": 0.03 * (float(r["dti"]) - 15),
            "revol_util": 0.01 * (util - 50),
        }

    def predict_proba(self, X: pd.DataFrame):
        out = []
        for _, r in X.iterrows():
            z = self.BASE + sum(self._terms(r).values())
            p = 1 / (1 + math.exp(-z))
            out.append([1 - p, p])
        return out

    def contributions(self, X: pd.DataFrame):
        terms = self._terms(X.iloc[0])
        return list(terms), [terms[k] for k in terms], self.BASE


@dataclass
class Thresholds:
    low: float
    high: float
    provisional: bool

    def as_dict(self) -> dict[str, float]:
        return {"low": self.low, "high": self.high}


def risk_group(p: float, t: Thresholds) -> str:
    """p < low -> Düşük, low <= p < high -> Orta, p >= high -> Yüksek."""
    if p < t.low:
        return "Düşük"
    if p < t.high:
        return "Orta"
    return "Yüksek"


class ModelService:
    def __init__(self, predictor: _Predictor, version: str, is_mock: bool, thresholds: Thresholds,
                 explainer: Explainer | None = None, auto_explainer: bool = True):
        self.predictor = predictor
        self.version = version
        self.is_mock = is_mock
        self.thresholds = thresholds
        if explainer is None and auto_explainer:
            try:
                explainer = build_explainer(predictor)
            except Exception:
                log.exception("Gerekçe servisi kurulamadı; tahminler gerekçesiz dönecek")
                explainer = None
        self.explainer = explainer

    @classmethod
    def from_settings(cls, s: Settings) -> "ModelService":
        if s.model_path.exists():
            # Pipeline içindeki FeatureDeriver vb. sınıflar src.* altından içe aktarılır
            if str(PROJECT_ROOT) not in sys.path:
                sys.path.insert(0, str(PROJECT_ROOT))
            import joblib

            predictor = joblib.load(s.model_path)
            log.info("Model yüklendi: %s", s.model_path)
            thresholds = _load_thresholds(s, model_sha256=_file_sha256(s.model_path))
            return cls(predictor, s.model_path.stem, False, thresholds)
        if not s.allow_mock_model:
            raise FileNotFoundError(f"Model dosyası yok: {s.model_path} (ALLOW_MOCK_MODEL=0)")
        log.warning("Model dosyası yok (%s); SAHTE model kullanılıyor.", s.model_path)
        return cls(MockModel(), MockModel.version, True, _load_thresholds(s))

    def margin_to_probability(self, margin: float) -> float | None:
        """Modelin ham log-odds değerini (gerekçe birimi) kalibre edilmiş olasılığa çevirir.

        Platt (sigmoid) kalibratörü varsa onu uygular: p = 1 / (1 + exp(a·f + b)). Kalibratör yoksa ham
        log-odds doğrudan lojistik fonksiyondan geçer. İzotonik ya da çok katlı kalibrasyonda dönüşüm
        log-odds'ta doğrusal olmadığından None döner.
        """
        cal = getattr(self.predictor, "calibrated_classifiers_", None)
        if cal is None:
            return 1.0 / (1.0 + math.exp(-margin))
        if len(cal) != 1 or len(getattr(cal[0], "calibrators", [])) != 1:
            return None
        c = cal[0].calibrators[0]
        if not (hasattr(c, "a_") and hasattr(c, "b_")):
            return None
        return 1.0 / (1.0 + math.exp(float(c.a_) * margin + float(c.b_)))

    def with_base_probability(self, explanation: dict | None) -> dict | None:
        """Gerekçeye taban olasılığı ekler (yoksa). Yalnızca bu modelin ürettiği gerekçeler için çağrılmalıdır."""
        if explanation is None or explanation.get("base_probability") is not None:
            return explanation
        try:
            bp = self.margin_to_probability(float(explanation["base_value"]))
        except Exception:
            log.exception("Taban olasılık hesaplanamadı (model=%s)", self.version)
            bp = None
        return {**explanation, "base_probability": None if bp is None else round(bp, 6)}

    def predict(self, app: LoanApplication, application_date) -> tuple[float, str, dict | None]:
        X = application_to_frame(app, application_date)
        p = float(self.predictor.predict_proba(X)[0][1])
        explanation = None
        if self.explainer is not None:
            try:
                explanation = self.with_base_probability(self.explainer.explain(X, app, application_date))
            except Exception:
                # Gerekçe hatası tahmini engellemez; günlüğe yazılır
                log.exception("Gerekçe üretilemedi (model=%s)", self.version)
        return p, risk_group(p, self.thresholds), explanation


def _file_sha256(path: Path) -> str:
    h = hashlib.sha256()
    with path.open("rb") as f:
        for chunk in iter(lambda: f.read(1 << 20), b""):
            h.update(chunk)
    return h.hexdigest()


def _load_thresholds(s: Settings, model_sha256: str | None = None) -> Thresholds:
    """Model kartında eşik varsa onu kullanır; yoksa geçici (provisional) eşiklere düşer.

    Karttaki eşikler kalibre edilmiş belirli bir modelin olasılıkları için seçilmiştir. Gerçek model
    yüklendiyse (model_sha256 verilir) ve kartta model_sha256 varsa ikisi eşleşmelidir; eşleşmezse
    (ör. MODEL_PATH başka bir model dosyasını gösteriyorsa) karttaki eşikler kullanılmaz.
    """
    card: Path = s.model_card_path
    if card.exists():
        data = json.loads(card.read_text(encoding="utf-8"))
        th = data.get("thresholds") or {}
        card_sha = data.get("model_sha256")
        if "low" in th and "high" in th:
            if model_sha256 is not None and card_sha and card_sha != model_sha256:
                log.error(
                    "Model kartı başka bir model dosyası için (kart: %s, sha256 %s…; yüklenen: %s, sha256 %s…). "
                    "Karttaki eşikler KULLANILMIYOR, geçici eşiklere düşülüyor. MODEL_PATH'i denetleyin.",
                    data.get("model_file"), card_sha[:12], s.model_path, model_sha256[:12],
                )
            else:
                if model_sha256 is not None and not card_sha:
                    log.warning("Model kartında model_sha256 yok; eşiklerin modele ait olduğu denetlenemedi: %s", card)
                return Thresholds(float(th["low"]), float(th["high"]), provisional=False)
        else:
            log.warning("Model kartında 'thresholds.low/high' yok: %s", card)
    if not 0 < s.low_threshold < s.high_threshold < 1:
        raise ValueError("Eşikler 0 < low < high < 1 olmalı")
    return Thresholds(s.low_threshold, s.high_threshold, provisional=True)
