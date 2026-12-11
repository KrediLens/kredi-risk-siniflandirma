"""KrediLens arka uç — istek/yanıt şemaları (Pydantic).

Girdi alanları src/data/leakage.py içindeki FEATURE_COLS ile birebir aynıdır (13 temel + 20 kredi raporu
alanı); sızıntı sütunları (grade, int_rate, installment, kredi sonrası alanlar) şemada YOKTUR ve gönderilirse
reddedilir.

Kredi raporu (büro) alanlarının 20'si de isteğe bağlıdır (T5.2, reports/features/feature_decision.json):
boş bırakılan alan modele eksik değer olarak gider (eğitim medyanı + eksiklik göstergesi). Bu alanları hiç
göndermeyen eski istemciler değişmeden çalışır.

Not: Buradaki sınırlar yalnızca "fiziksel olarak anlamsız" değerleri eler (ör. negatif gelir) ve 422 döndürür.
Hepsi eğitim verisinde görülen en büyük değerin üstündedir (reports/input_ranges.json "max"; testli).
Veriden öğrenilen uyarı aralıkları (T7.4) isteği reddetmez; input_warnings.py yanıta uyarı listesi ekler.
"""
from __future__ import annotations

from datetime import date, datetime
from enum import Enum
from typing import Any, Literal, Optional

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


class BureauFields(BaseModel):
    """T5.2 ile eklenen 20 kredi raporu alanı (src/data/leakage.py BUREAU_FEATURE_COLS ile aynı ad ve sıra).

    Hepsi isteğe bağlıdır; boş (None) = bilinmiyor. `mths_since_last_delinq` boşsa veri kümesindeki anlamıyla
    "kayıtlı gecikme yok" demektir. Sınırlar yalnızca anlamsız (negatif) değerleri eler.
    """

    acc_open_past_24mths: Optional[int] = Field(None, ge=0, le=1000, description="Son 24 ayda açılan hesap")
    bc_open_to_buy: Optional[float] = Field(None, ge=0, le=1e9, description="Kredi kartlarında kullanılabilir limit ($)")
    mths_since_recent_bc: Optional[int] = Field(None, ge=0, le=1200, description="En yeni kredi kartından bu yana geçen ay")
    total_bc_limit: Optional[float] = Field(None, ge=0, le=1e9, description="Toplam kredi kartı limiti ($)")
    revol_bal: Optional[float] = Field(None, ge=0, le=1e9, description="Toplam döner kredi bakiyesi ($)")
    bc_util: Optional[float] = Field(None, ge=0, le=1000, description="Kredi kartı kullanım oranı (%)")
    avg_cur_bal: Optional[float] = Field(None, ge=0, le=1e9, description="Hesap başına ortalama bakiye ($)")
    mo_sin_old_il_acct: Optional[int] = Field(None, ge=0, le=1200, description="En eski taksitli hesabın yaşı (ay)")
    tot_hi_cred_lim: Optional[float] = Field(None, ge=0, le=1e9, description="Toplam kredi limiti ($)")
    mths_since_recent_inq: Optional[int] = Field(None, ge=0, le=1200, description="Son sorgudan bu yana geçen ay")
    mo_sin_old_rev_tl_op: Optional[int] = Field(None, ge=0, le=1200, description="En eski döner hesabın yaşı (ay)")
    num_tl_op_past_12m: Optional[int] = Field(None, ge=0, le=1000, description="Son 12 ayda açılan hesap")
    total_acc: Optional[int] = Field(None, ge=0, le=1000, description="Kredi dosyasındaki toplam hesap sayısı")
    num_il_tl: Optional[int] = Field(None, ge=0, le=1000, description="Taksitli hesap sayısı")
    mo_sin_rcnt_tl: Optional[int] = Field(None, ge=0, le=1200, description="En yeni hesabın yaşı (ay)")
    total_rev_hi_lim: Optional[float] = Field(None, ge=0, le=1e9, description="Toplam döner kredi limiti ($)")
    total_bal_ex_mort: Optional[float] = Field(None, ge=0, le=1e9, description="Konut kredisi hariç toplam bakiye ($)")
    total_il_high_credit_limit: Optional[float] = Field(None, ge=0, le=1e9, description="Taksitli kredilerin toplam limiti ($)")
    percent_bc_gt_75: Optional[float] = Field(None, ge=0, le=100, description="Kullanımı %75'i aşan kart payı (%)")
    mths_since_last_delinq: Optional[int] = Field(
        None, ge=0, le=1200, description="Son gecikmeden bu yana geçen ay; boş = kayıtlı gecikme yok")


BUREAU_FIELDS: tuple[str, ...] = tuple(BureauFields.model_fields)


class LoanApplication(BureauFields):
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
    base_probability: Optional[float] = Field(
        None,
        description="Taban değerin kalibre edilmiş olasılığı (tüm etkenler ortalamadayken). Kalibrasyon log-odds'ta "
        "doğrusal olduğu için ara olasılıklar bununla ve son olasılıkla tam hesaplanabilir; bilinmiyorsa boş.",
    )
    factors: list[ExplanationFactor] = Field(..., description="Tüm değişken grupları, etkisi büyükten küçüğe")
    summary: list[str] = Field(..., description="En etkili gerekçelerin Türkçe cümleleri")


class InputWarning(BaseModel):
    """Eğitim verisinin olağan aralığı dışındaki girdi (T7.4, reports/input_ranges.json). İstek reddedilmez."""

    field: str = Field(..., description="Alan adı (türetilmiş alanlar: credit_age_months, fico_mean, loan_to_income)")
    label: str = Field(..., description="Türkçe alan adı")
    group: Optional[str] = Field(None, description="base, bureau ya da derived")
    kind: Literal["below", "above", "rare_category"]
    value: float | str = Field(..., description="Denetlenen değer (türetilmiş alanlarda hesaplanan değer)")
    unit: Optional[str] = None
    warn_below: Optional[float] = Field(None, description="Uyarı aralığının alt ucu (sayısal alanlar)")
    warn_above: Optional[float] = Field(None, description="Uyarı aralığının üst ucu (sayısal alanlar)")
    message: str = Field(..., description="Kullanıcıya gösterilecek Türkçe cümle")


class PredictionResponse(BaseModel):
    prediction_id: Optional[int] = Field(..., description="Kayıtlı tahminin numarası; kayıt yazılmadıysa boş")
    application_id: Optional[int] = Field(None, description="Kayıtlı başvurunun numarası; kayıt yazılmadıysa boş")
    saved: bool = Field(True, description="Başvuru ve tahmin veritabanına yazıldı mı (save=false ise hayır)")
    probability_default: float = Field(..., description="Temerrüt olasılığı (0–1)")
    risk_group: RiskGroup
    model_version: str
    is_mock_model: bool
    thresholds: dict[str, float]
    thresholds_provisional: bool
    explanation: Optional[Explanation] = Field(None, description="Gerekçe; üretilemezse boş")
    input_warnings: list[InputWarning] = Field(
        default_factory=list, description="Eğitim aralığı dışındaki girdiler (boş = uyarı yok)")
    input_warnings_checked: bool = Field(
        False, description="Girdi aralığı tablosu yüklü mü; false ise uyarı denetimi yapılmadı")
    created_at: datetime


# ---------------------------------------------------------------------------
# Başvuru geçmişi
# ---------------------------------------------------------------------------
class PredictionBrief(BaseModel):
    prediction_id: int
    probability_default: float
    risk_group: RiskGroup
    model_version: str
    is_mock_model: bool
    created_at: datetime


class ApplicationListItem(BaseModel):
    id: int
    created_at: datetime
    loan_amnt: float
    purpose: str
    annual_inc: float
    fico_range_low: int
    fico_range_high: int
    prediction: Optional[PredictionBrief] = Field(None, description="Başvurunun son tahmini")


class ApplicationList(BaseModel):
    total: int = Field(..., description="Kayıtlı başvuru sayısı (sayfalamadan bağımsız)")
    limit: int
    offset: int
    items: list[ApplicationListItem] = Field(..., description="En yeniden eskiye")


class StoredApplication(BureauFields):
    """Kaydedilmiş başvurunun girdileri (LoanApplication alanları; application_date her zaman doludur).
    Kredi raporu alanları eklenmeden önce kaydedilmiş başvurularda bu 20 alan boş döner."""

    loan_amnt: float
    annual_inc: float
    dti: float
    emp_length: Optional[int] = None
    home_ownership: str
    purpose: str
    fico_range_low: int
    fico_range_high: int
    open_acc: int
    delinq_2yrs: int
    revol_util: Optional[float] = None
    inq_last_6mths: int
    earliest_cr_line: date
    application_date: date


class StoredPrediction(BaseModel):
    prediction_id: int
    probability_default: float
    risk_group: RiskGroup
    model_version: str
    is_mock_model: bool
    thresholds: dict[str, float]
    thresholds_provisional: Optional[bool] = Field(
        None, description="Eşikler geçici mi; kayıtla birlikte saklanmadığı için bilinmiyorsa boş"
    )
    explanation: Optional[Explanation] = None
    created_at: datetime


class ApplicationDetail(BaseModel):
    id: int
    created_at: datetime
    request_id: Optional[str] = None
    application: StoredApplication
    prediction: Optional[StoredPrediction] = Field(None, description="Başvurunun son tahmini")
    input_warnings: list[InputWarning] = Field(
        default_factory=list, description="Kayıtlı girdilerin şu anki aralık tablosuna göre uyarıları")
    input_warnings_checked: bool = False


class HealthResponse(BaseModel):
    status: Literal["ok", "degraded"]
    database: Literal["ok", "error"]
    model_version: str
    is_mock_model: bool


# ---------------------------------------------------------------------------
# Portföy özeti
# ---------------------------------------------------------------------------
class GroupStats(BaseModel):
    risk_group: RiskGroup
    count: int
    share: float = Field(..., description="Toplam içindeki pay (0–1)")
    mean_probability: Optional[float] = None


class DailyCounts(BaseModel):
    date: str
    total: int
    counts: dict[str, int]


class StatsFilters(BaseModel):
    start: Optional[date] = None
    end: Optional[date] = None
    model_version: Optional[str] = None
    include_mock: bool


class StatsSummary(BaseModel):
    filters: StatsFilters
    total: int
    mock_predictions: int
    mean_probability: Optional[float] = None
    groups: list[GroupStats]
    daily: list[DailyCounts]
    by_model_version: dict[str, int]


# ---------------------------------------------------------------------------
# Model ölçütleri
# ---------------------------------------------------------------------------
class ModelMetrics(BaseModel):
    name: str
    family: str
    weighting: Optional[str] = None
    n_trees: Optional[int] = None
    params: Optional[dict[str, Any]] = None
    metrics: dict[str, dict[str, Optional[float]]] = Field(..., description="Küme adı -> ölçütler")
    ci: Optional[dict[str, Any]] = Field(None, description="Doğrulama B bootstrap %95 aralıkları")
    diff_vs_lr: Optional[dict[str, Any]] = Field(None, description="Doğrulama B, LR'ye göre eşli fark")
    diff_vs_main: Optional[dict[str, Any]] = Field(None, description="Doğrulama B, önceki ana modele göre eşli fark")
    source_task: Optional[str] = Field(None, description="Modelin eğitildiği görev (ör. T5.2)")
    n_input_columns: Optional[int] = Field(None, description="Modelin beklediği ham girdi sayısı")
    is_active: bool = Field(..., description="API'de şu an yüklü model mi")


class ModelMetricsResponse(BaseModel):
    source: str
    task: Optional[str] = None
    git_commit: Optional[str] = None
    evaluation_set: str
    evaluation_set_description: Optional[str] = None
    test_set_opened: bool
    main_model_candidate: Optional[dict[str, Any]] = None
    main_model: Optional[dict[str, Any]] = Field(
        None, description="Seçilen ana model (T5.1 sonrası dosyalar): name, previous, changed, rule, reason")
    active_model_version: Optional[str] = None
    models: list[ModelMetrics]
    notes: list[str]


# ---------------------------------------------------------------------------
# Test kümesi sonuçları
# ---------------------------------------------------------------------------
class TestResultsResponse(BaseModel):
    """GET /models/test-results: final_test.py çıktısı, sayılar değiştirilmeden."""

    __test__ = False  # pytest bu sınıfı test sınıfı sanmasın

    source: str
    tables: list[str] = Field(..., description="Okunan tablo dosyaları (t04, t06, t07)")
    task: Optional[str] = None
    run_at: Optional[str] = None
    evaluation_set: Optional[str] = None
    n: Optional[int] = Field(None, description="Test kümesindeki kredi sayısı")
    model: dict[str, Optional[str]] = Field(..., description="Değerlendirilen model: version, sha256")
    active_model_version: Optional[str] = None
    model_matches_active: Optional[bool] = Field(None, description="Değerlendirilen model API'de yüklü model mi")
    frozen: dict[str, Any] = Field(..., description="Dondurulmuş eşikler, LGD, manifesto SHA-256")
    freeze_verified: Optional[bool] = None
    protocol: Optional[dict[str, Any]] = None
    hypotheses: dict[str, Any] = Field(..., description="H2, H3, H4, H5, H8")
    calibration: Optional[dict[str, Any]] = None
    reported_metrics: Optional[dict[str, Any]] = None
    risk_groups: Optional[list[dict[str, Any]]] = Field(None, description="t06: Düşük / Orta / Yüksek")
    quarters: Optional[list[dict[str, Any]]] = Field(None, description="t07: 2015 çeyrekleri")
