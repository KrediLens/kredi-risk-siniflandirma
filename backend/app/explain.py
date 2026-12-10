"""KrediLens arka uç — SHAP tabanlı Türkçe gerekçe servisi.

Yöntem
------
Ağaç modellerinde (LightGBM, XGBoost) SHAP değerleri modelin kendi TreeSHAP uygulamasıyla hesaplanır
(LightGBM `pred_contrib=True`, XGBoost `pred_contribs=True`); ayrı `shap` paketi gerekmez ve sonuç
`shap.TreeExplainer` ile aynıdır. Lojistik regresyonda katkı = katsayı × (ön işlenmiş) değer.

Katkılar **log-odds** birimindedir: taban değer + katkılar toplamı = modelin ham log-odds çıktısı.
Model dosyasına kalibratör eklenirse (T4.3) gerekçe, kalibratörün içindeki ağaç modeli üzerinden
hesaplanır. Kalibrasyon tekdüze olduğundan katkının yönü (riski artırıyor / azaltıyor) değişmez.

Ön işleme 13 ham girdiyi ~30 sütuna çevirir (one-hot, türetilmiş sütunlar). Kullanıcıya anlamlı
gerekçe için bu sütunların katkıları ham değişken gruplarına toplanır (FEATURE_GROUPS).

T5.2 modeli (lgbm_bureau20) buna 20 kredi raporu alanını ekler. Her büro alanı kendi grubudur; ön işlemenin
ürettiği eksiklik göstergesi (missingindicator_<alan>) aynı alanın grubuna toplanır. Böylece boş bırakılan
bir alanın etkisi de o alanın satırında, değeri "bilinmiyor" olarak görünür.

Özet (H6: her başvuruda 3 Türkçe gerekçe)
-----------------------------------------
`summary`, etkisi sıfır olmayan ve değeri başvuruda BİLİNEN gruplardan mutlak katkısı en büyük 3 tanesinin
cümlesidir. Boş bırakılan alanlar ("bilinmiyor", tutar/gelirde "hesaplanamadı") özete girmez: model eksikliğin
kendisinden de öğrenir, ama "X (bilinmiyor) riski azaltıyor" kullanıcıya başvurunun bir özelliği gibi okunur.
"Kayıtlı gecikme yok" bilinen bir değerdir, özete girebilir. `factors` her zaman bütün grupları içerir; boş
alanların katkısı orada görünür ve taban + katkılar toplamı modelin çıktısına eşit kalır.
"""
from __future__ import annotations

import logging
import math
from datetime import date
from typing import Any, Callable

import numpy as np
import pandas as pd

from .schemas import BUREAU_FIELDS, LoanApplication

log = logging.getLogger("kredilens.explain")

TOP_K = 3  # özet metinde gösterilecek en etkili gerekçe sayısı (H6, Hafta 1 ölçütü: 3 Türkçe gerekçe)

# ---------------------------------------------------------------------------
# Ön işleme çıktı sütunu -> kullanıcıya gösterilen değişken grubu
# (src/models/preprocessing.py: NUMERIC_COLS, INCOME_COLS, FLAG_COLS, CATEGORICAL_COLS)
# ---------------------------------------------------------------------------
FEATURE_GROUPS: dict[str, str] = {
    "loan_amnt": "loan_amnt",
    "annual_inc": "annual_inc",
    "dti": "dti",
    "open_acc": "open_acc",
    "delinq_2yrs": "delinq_2yrs",
    "revol_util": "revol_util",
    "inq_last_6mths": "inq_last_6mths",
    "feat_fico_mean": "fico",
    "feat_credit_age_months": "credit_age",
    "feat_emp_length_num": "emp_length",
    "feat_emp_length_missing": "emp_length",
    "feat_loan_to_income": "loan_to_income",
}
CATEGORICAL_PREFIXES = {"home_ownership_": "home_ownership", "purpose_": "purpose"}
MISSING_INDICATOR_PREFIX = "missingindicator_"   # SimpleImputer(add_indicator=True) çıktısı

BASE_GROUP_LABELS: dict[str, str] = {
    "loan_amnt": "Kredi tutarı",
    "annual_inc": "Yıllık gelir",
    "dti": "Borç/gelir oranı",
    "open_acc": "Açık kredi hesabı sayısı",
    "delinq_2yrs": "Son 2 yıldaki gecikme sayısı",
    "revol_util": "Döner kredi kullanım oranı",
    "inq_last_6mths": "Son 6 aydaki kredi sorgusu",
    "fico": "FICO puanı",
    "credit_age": "Kredi geçmişinin uzunluğu",
    "emp_length": "Çalışma süresi",
    "loan_to_income": "Kredi tutarının gelire oranı",
    "home_ownership": "Ev sahipliği durumu",
    "purpose": "Kredi amacı",
}

# Kredi raporu alanları: etiketler reports/features/feature_decision.json "column_descriptions" ile aynıdır
# (mths_since_last_delinq'teki "eksik = hiç gecikme yok" notu etikette değil, değer metninde verilir).
BUREAU_LABELS: dict[str, str] = {
    "acc_open_past_24mths": "Son 24 ayda açılan hesap",
    "bc_open_to_buy": "Kredi kartlarında kullanılabilir limit",
    "mths_since_recent_bc": "En yeni kredi kartından bu yana geçen ay",
    "total_bc_limit": "Toplam kredi kartı limiti",
    "revol_bal": "Toplam döner kredi bakiyesi",
    "bc_util": "Kredi kartı kullanım oranı",
    "avg_cur_bal": "Hesap başına ortalama bakiye",
    "mo_sin_old_il_acct": "En eski taksitli hesabın yaşı (ay)",
    "tot_hi_cred_lim": "Toplam kredi limiti",
    "mths_since_recent_inq": "Son sorgudan bu yana geçen ay",
    "mo_sin_old_rev_tl_op": "En eski döner hesabın yaşı (ay)",
    "num_tl_op_past_12m": "Son 12 ayda açılan hesap",
    "total_acc": "Kredi dosyasındaki toplam hesap sayısı",
    "num_il_tl": "Taksitli hesap sayısı",
    "mo_sin_rcnt_tl": "En yeni hesabın yaşı (ay)",
    "total_rev_hi_lim": "Toplam döner kredi limiti",
    "total_bal_ex_mort": "Konut kredisi hariç toplam bakiye",
    "total_il_high_credit_limit": "Taksitli kredilerin toplam limiti",
    "percent_bc_gt_75": "Kullanımı %75'i aşan kart payı",
    "mths_since_last_delinq": "Son gecikmeden bu yana geçen ay",
}
GROUP_LABELS: dict[str, str] = {**BASE_GROUP_LABELS, **BUREAU_LABELS}

# Büro alanlarının gösterim biçimi
BUREAU_MONEY = {"bc_open_to_buy", "total_bc_limit", "revol_bal", "avg_cur_bal", "tot_hi_cred_lim",
                "total_rev_hi_lim", "total_bal_ex_mort", "total_il_high_credit_limit"}
BUREAU_PERCENT = {"bc_util", "percent_bc_gt_75"}
BUREAU_MONTHS = {"mths_since_recent_bc", "mo_sin_old_il_acct", "mths_since_recent_inq", "mo_sin_old_rev_tl_op",
                 "mo_sin_rcnt_tl", "mths_since_last_delinq"}
UNKNOWN_TEXT = "bilinmiyor"
NOT_COMPUTED_TEXT = "hesaplanamadı"       # tutar/gelir: gelir 0 ise
NO_DELINQ_TEXT = "kayıtlı gecikme yok"   # mths_since_last_delinq boşsa (veri kümesindeki anlamı)
# Bu değerlerdeki gruplar özete (summary) girmez; factors listesinde kalır.
MISSING_VALUE_TEXTS = frozenset({UNKNOWN_TEXT, NOT_COMPUTED_TEXT})

HOME_TR = {"MORTGAGE": "ipotekli konut", "RENT": "kiracı", "OWN": "ev sahibi", "OTHER": "diğer"}
PURPOSE_TR = {
    "car": "araç", "credit_card": "kredi kartı borcu", "debt_consolidation": "borç birleştirme",
    "educational": "eğitim", "home_improvement": "ev tadilatı", "house": "konut",
    "major_purchase": "büyük alışveriş", "medical": "sağlık", "moving": "taşınma", "other": "diğer",
    "renewable_energy": "yenilenebilir enerji", "small_business": "küçük işletme",
    "vacation": "tatil", "wedding": "düğün",
}


def feature_group(column: str) -> str:
    """Ön işleme çıktı sütununu değişken grubuna eşler; bilinmeyen sütun kendi grubudur."""
    if column in FEATURE_GROUPS:
        return FEATURE_GROUPS[column]
    if column.startswith(MISSING_INDICATOR_PREFIX):      # eksiklik göstergesi -> alanın kendi grubu
        return column[len(MISSING_INDICATOR_PREFIX):]
    for prefix, group in CATEGORICAL_PREFIXES.items():
        if column.startswith(prefix):
            return group
    return column


def _tr_num(v: float, nd: int = 0) -> str:
    """Türkçe sayı biçimi: 12.500 / 15,5."""
    s = f"{v:,.{nd}f}"
    return s.replace(",", "_").replace(".", ",").replace("_", ".")


def _months_between(start: date, end: date) -> int:
    return (end.year - start.year) * 12 + (end.month - start.month)


def _bureau_value(field: str, v: float | int | None) -> str:
    if v is None:
        return NO_DELINQ_TEXT if field == "mths_since_last_delinq" else UNKNOWN_TEXT
    if field in BUREAU_MONEY:
        return f"{_tr_num(v)} $"
    if field in BUREAU_PERCENT:
        return f"%{_tr_num(v, 1)}"
    if field in BUREAU_MONTHS:
        return f"{int(v)} ay"
    return str(int(v))


def display_values(app: LoanApplication, application_date: date) -> dict[str, str]:
    """Her değişken grubu için kullanıcıya gösterilecek girdi değeri."""
    emp = app.emp_length
    emp_txt = (UNKNOWN_TEXT if emp is None else "1 yıldan az" if emp == 0
               else "10 yıl ve üzeri" if emp >= 10 else f"{emp} yıl")
    age = _months_between(app.earliest_cr_line, application_date)
    ratio = app.loan_amnt / app.annual_inc if app.annual_inc > 0 else float("nan")
    return {
        "loan_amnt": f"{_tr_num(app.loan_amnt)} $",
        "annual_inc": f"{_tr_num(app.annual_inc)} $",
        "dti": f"%{_tr_num(app.dti, 1)}",
        "open_acc": str(app.open_acc),
        "delinq_2yrs": str(app.delinq_2yrs),
        "revol_util": UNKNOWN_TEXT if app.revol_util is None else f"%{_tr_num(app.revol_util, 1)}",
        "inq_last_6mths": str(app.inq_last_6mths),
        "fico": f"{app.fico_range_low}–{app.fico_range_high}",
        "credit_age": f"{age // 12} yıl {age % 12} ay",
        "emp_length": emp_txt,
        "loan_to_income": NOT_COMPUTED_TEXT if math.isnan(ratio) else _tr_num(ratio, 2),
        "home_ownership": HOME_TR.get(app.home_ownership.value, app.home_ownership.value),
        "purpose": PURPOSE_TR.get(app.purpose.value, app.purpose.value),
        **{f: _bureau_value(f, getattr(app, f)) for f in BUREAU_FIELDS},
    }


# ---------------------------------------------------------------------------
# Modelden katkı çıkarma
# ---------------------------------------------------------------------------
# Katkı fonksiyonu: tek satırlık ham girdi -> (sütun adları, katkılar, taban değer)
ContribFn = Callable[[pd.DataFrame], tuple[list[str], np.ndarray, float]]


def _unwrap(est: Any) -> Any:
    """Kalibratör / dondurucu sarmalayıcılarını soyup içteki modeli döndürür.
    CalibratedClassifierCV birden çok kat içeriyorsa ilk katın modeli kullanılır."""
    for _ in range(10):
        if hasattr(est, "calibrated_classifiers_"):
            est = est.calibrated_classifiers_[0].estimator
        elif type(est).__name__ == "FrozenEstimator":
            est = est.estimator
        else:
            return est
    return est


def _split_pipeline(model: Any):
    """(ön işleme, sınıflandırıcı) çiftini döndürür; ayrılamazsa (None, model)."""
    from sklearn.pipeline import Pipeline

    m = _unwrap(model)
    if isinstance(m, Pipeline) and len(m.steps) >= 2:
        pre, clf = m[:-1], _unwrap(m.steps[-1][1])
        if isinstance(clf, Pipeline):          # iç içe hat: içteki ön işlemeyi de ekle
            inner_pre, clf = _split_pipeline(clf)
            pre = Pipeline([("outer", pre), ("inner", inner_pre)]) if inner_pre is not None else pre
        return pre, clf
    return None, m


def build_contrib_fn(model: Any) -> tuple[ContribFn, str] | None:
    """Modele uygun katkı fonksiyonunu kurar. Desteklenmeyen modelde None (gerekçe üretilmez)."""
    if hasattr(model, "contributions"):          # sahte model kendi katkılarını verir
        return model.contributions, "mock_linear"

    pre, clf = _split_pipeline(model)
    if pre is None:
        log.warning("Gerekçe üretilemiyor: model bir ön işleme + sınıflandırıcı hattı değil (%s)",
                    type(model).__name__)
        return None
    kind = type(clf).__name__

    def _transform(X: pd.DataFrame) -> pd.DataFrame:
        Z = pre.transform(X)
        return Z if isinstance(Z, pd.DataFrame) else pd.DataFrame(Z, columns=pre.get_feature_names_out())

    if kind == "LGBMClassifier":
        def fn(X):
            Z = _transform(X)
            out = np.asarray(clf.predict(Z, pred_contrib=True))[0]
            return list(Z.columns), out[:-1], float(out[-1])
        return fn, "tree_shap"

    if kind == "XGBClassifier":
        import xgboost as xgb

        def fn(X):
            Z = _transform(X)
            out = clf.get_booster().predict(xgb.DMatrix(Z), pred_contribs=True)[0]
            return list(Z.columns), np.asarray(out[:-1]), float(out[-1])
        return fn, "tree_shap"

    if kind == "LogisticRegression":
        def fn(X):
            Z = _transform(X)
            return list(Z.columns), clf.coef_[0] * Z.to_numpy()[0], float(clf.intercept_[0])
        return fn, "linear_logit"

    log.warning("Gerekçe üretilemiyor: desteklenmeyen sınıflandırıcı %s", kind)
    return None


# ---------------------------------------------------------------------------
# Gerekçe nesnesi
# ---------------------------------------------------------------------------
def _sentence(label: str, value: str, contribution: float) -> str:
    effect = "riski artırıyor" if contribution > 0 else "riski azaltıyor"
    return f"{label} ({value}) {effect}."


class Explainer:
    def __init__(self, contrib_fn: ContribFn, method: str, top_k: int = TOP_K):
        self.contrib_fn = contrib_fn
        self.method = method
        self.top_k = top_k

    def explain(self, X: pd.DataFrame, app: LoanApplication, application_date: date) -> dict:
        columns, contrib, base = self.contrib_fn(X)

        grouped: dict[str, float] = {}
        for col, c in zip(columns, contrib):
            g = feature_group(str(col))
            grouped[g] = grouped.get(g, 0.0) + float(c)

        values = display_values(app, application_date)
        factors = [
            {
                "feature": g,
                "label": GROUP_LABELS.get(g, g),
                "value": values.get(g, ""),
                "contribution": round(c, 6),
                "direction": "increases_risk" if c > 0 else "decreases_risk",
            }
            for g, c in sorted(grouped.items(), key=lambda kv: abs(kv[1]), reverse=True)
        ]
        top = [f for f in factors
               if f["contribution"] != 0 and f["value"] not in MISSING_VALUE_TEXTS][: self.top_k]
        return {
            "method": self.method,
            "unit": "log_odds",
            "base_value": round(base, 6),
            "factors": factors,
            "summary": [_sentence(f["label"], f["value"], f["contribution"]) for f in top],
        }


def build_explainer(model: Any) -> Explainer | None:
    built = build_contrib_fn(model)
    return Explainer(*built) if built else None
