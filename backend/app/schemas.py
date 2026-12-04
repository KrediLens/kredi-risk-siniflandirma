"""KrediLens arka uç — istek/yanıt şemaları (Pydantic).

Girdi alanları src/data/leakage.py içindeki FEATURE_COLS ile birebir aynıdır; sızıntı sütunları
(grade, int_rate, installment, kredi sonrası alanlar) şemada YOKTUR ve gönderilirse reddedilir.

Not: Buradaki sınırlar yalnızca "fiziksel olarak anlamsız" değerleri eler (ör. negatif gelir).
Veriden öğrenilen makul/uyarı aralıkları T7.4'te (reports/input_ranges.json) gelince eklenecek.
"""
from __future__ import annotations

from datetime import date, datetime
from enum import Enum
from typing import Literal, Optional

from pydantic import BaseModel, ConfigDict, Field, field_validator


class HomeOwnership(str, Enum):
    MORTGAGE = "MORTGAGE"
    RENT = "RENT"
    OWN = "OWN"
    OTHER = "OTHER"


class Purpose(str, Enum):
    car = "car"
    credit_card = "credit_card"
    debt_consolidation = "debt_consolidation"
    educational = "educational"
    home_improvement = "home_improvement"
    house = "house"
    major_purchase = "major_purchase"
    medical = "medical"
    moving = "moving"
    other = "other"
    renewable_energy = "renewable_energy"
    small_business = "small_business"
    vacation = "vacation"
    wedding = "wedding"


RiskGroup = Literal["Düşük", "Orta", "Yüksek"]


class LoanApplication(BaseModel):
    """Başvuru anında bilinen bilgiler."""

    model_config = ConfigDict(extra="forbid")  # bilinmeyen/sızıntı alanları reddedilir

    loan_amnt: float = Field(..., gt=0, le=1_000_000, description="İstenen kredi tutarı ($)")
    annual_inc: float = Field(..., ge=0, le=100_000_000, description="Yıllık gelir ($)")
    dti: float = Field(..., ge=0, le=1000, description="Borç/gelir oranı (%)")
    emp_length: Optional[int] = Field(None, ge=0, le=10, description="Çalışma süresi (yıl, 10 = 10+); bilinmiyorsa boş")
    home_ownership: HomeOwnership
    purpose: Purpose
    fico_range_low: int = Field(..., ge=300, le=850)
    fico_range_high: int = Field(..., ge=300, le=850)
    open_acc: int = Field(..., ge=0, le=200)
    delinq_2yrs: int = Field(..., ge=0, le=100)
    revol_util: Optional[float] = Field(None, ge=0, le=1000, description="Döner kredi kullanımı (%)")
    inq_last_6mths: int = Field(..., ge=0, le=100)
    earliest_cr_line: date = Field(..., description="En eski kredi hesabının açılış tarihi")
    application_date: Optional[date] = Field(
        None, description="Başvuru tarihi (hesap yaşı için issue_d yerine geçer); boşsa bugün"
    )

    @field_validator("fico_range_high")
    @classmethod
    def _fico_order(cls, v: int, info):
        low = info.data.get("fico_range_low")
        if low is not None and v < low:
            raise ValueError("fico_range_high, fico_range_low'dan küçük olamaz")
        return v

    @field_validator("earliest_cr_line")
    @classmethod
    def _not_future(cls, v: date):
        if v > date.today():
            raise ValueError("earliest_cr_line gelecekte olamaz")
        return v


class ExplanationFactor(BaseModel):
    feature: str = Field(..., description="Değişken grubu kodu (ör. fico, purpose)")
    label: str = Field(..., description="Türkçe değişken adı")
    value: str = Field(..., description="Başvurudaki değer (gösterim için biçimlendirilmiş)")
    contribution: float = Field(..., description="Log-odds katkısı; pozitif = riski artırır")
    direction: Literal["increases_risk", "decreases_risk"]


class Explanation(BaseModel):
    method: Literal["tree_shap", "linear_logit", "mock_linear"]
    unit: Literal["log_odds"]
    base_value: float = Field(..., description="Modelin taban log-odds değeri")
    factors: list[ExplanationFactor] = Field(..., description="Tüm değişken grupları, etkisi büyükten küçüğe")
    summary: list[str] = Field(..., description="En etkili gerekçelerin Türkçe cümleleri")


class PredictionResponse(BaseModel):
    prediction_id: int
    probability_default: float = Field(..., description="Temerrüt olasılığı (0–1)")
    risk_group: RiskGroup
    model_version: str
    is_mock_model: bool
    thresholds: dict[str, float]
    thresholds_provisional: bool
    explanation: Optional[Explanation] = Field(None, description="Gerekçe; üretilemezse boş")
    created_at: datetime


class HealthResponse(BaseModel):
    status: Literal["ok", "degraded"]
    database: Literal["ok", "error"]
    model_version: str
    is_mock_model: bool
