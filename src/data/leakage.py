"""KrediLens — sızıntı kuralları (İP 2).

İki katmanlı yaklaşım (Hafta 2 raporu, Bölüm 2.2):
  1) Beyaz liste: ham dosyadan yalnızca READ_COLS okunur; modele yalnızca FEATURE_COLS girer.
  2) Belgelenmiş dışlama listesi: başvuru anında bilinmeyen sütunlar gerekçesiyle burada durur ve
     assert_no_leakage() ile her çalıştırmada denetlenir.
Soru her sütun için aynıdır: "Bu değer, kredi onaylanmadan önce biliniyor muydu?"
"""
from __future__ import annotations

from typing import Iterable

import numpy as np
import pandas as pd

# ---------------------------------------------------------------------------
# Süzme / bölme / karşılaştırma için gereken ama modele GİRMEYEN sütunlar
# ---------------------------------------------------------------------------
ID_COL = "id"
TARGET_COL = "loan_status"          # Fully Paid -> 0, Charged Off -> 1
TERM_COL = "term"                   # yalnızca " 36 months"
DATE_COL = "issue_d"                # yalnızca bölme ve hesap yaşı hesabı
BENCHMARK_COL = "grade"             # yalnızca H4 karşılaştırması, ayrı dosyada

# ---------------------------------------------------------------------------
# Beyaz liste: 12 bağımsız değişkenin ham sütunları (Hafta 2, Bölüm 2.3)
# ---------------------------------------------------------------------------
FEATURE_COLS = [
    "loan_amnt",         # kredi tutarı (başvuruda istenen)
    "annual_inc",        # yıllık gelir
    "dti",               # borç/gelir oranı
    "emp_length",        # çalışma süresi (metin)
    "home_ownership",    # ev sahipliği
    "purpose",           # kredi amacı
    "fico_range_low",    # FICO aralığı (başvuru anı)
    "fico_range_high",
    "open_acc",          # açık hesap sayısı
    "delinq_2yrs",       # son 2 yıldaki gecikme
    "revol_util",        # döner kredi kullanım oranı
    "inq_last_6mths",    # son 6 aydaki sorgu
    "earliest_cr_line",  # en eski kredi hesabı (issue_d ile farkı alınır)
]

READ_COLS = [ID_COL, TERM_COL, DATE_COL, TARGET_COL, BENCHMARK_COL, *FEATURE_COLS]

# ---------------------------------------------------------------------------
# Dışlama listesi
# ---------------------------------------------------------------------------
# A) Kurumun kendi risk değerlendirmesini taşıyan sütunlar
INSTITUTION_RISK_COLS = {
    "grade": "Kurumun A–G notu; yalnızca karşılaştırma ölçütü",
    "sub_grade": "Kurumun A1–G5 alt notu",
    "int_rate": "Faiz oranı nota göre belirlenir -> notu sızdırır",
    "installment": "Taksit = f(tutar, faiz, vade) -> faizi, dolayısıyla notu sızdırır",
}

# B) Kredi verildikten sonra oluşan sütunlar
POST_LOAN_COLS = {
    "total_pymnt": "Toplam ödenen tutar",
    "total_pymnt_inv": "Yatırımcıya ödenen toplam",
    "total_rec_prncp": "Tahsil edilen anapara",
    "total_rec_int": "Tahsil edilen faiz",
    "total_rec_late_fee": "Tahsil edilen gecikme ücreti",
    "recoveries": "Batık sonrası tahsilat (>0 ise kredi batmıştır)",
    "collection_recovery_fee": "Tahsilat masrafı",
    "last_pymnt_d": "Son ödeme tarihi",
    "last_pymnt_amnt": "Son ödeme tutarı",
    "next_pymnt_d": "Sonraki ödeme tarihi",
    "out_prncp": "Kalan anapara",
    "out_prncp_inv": "Yatırımcı payı kalan anapara",
    "last_credit_pull_d": "Son kredi raporu çekim tarihi (kredi sonrası güncellenir)",
    "last_fico_range_high": "Kredinin son döneminde çekilen FICO (batıkta belirgin düşer)",
    "last_fico_range_low": "Kredinin son döneminde çekilen FICO",
    "funded_amnt_inv": "Yatırımcıların fonladığı tutar (onay sonrası)",
    "pymnt_plan": "Ödeme planı bayrağı",
    "debt_settlement_flag": "Borç uzlaşması bayrağı",
    "debt_settlement_flag_date": "Borç uzlaşması tarihi",
    "deferral_term": "Hardship programı erteleme süresi",
    "payment_plan_start_date": "Hardship ödeme planı başlangıcı",
    "orig_projected_additional_accrued_interest": "Hardship ek faiz tahmini",
}
POST_LOAN_PREFIXES = ("hardship", "settlement")

EXCLUDED_FROM_MODEL = {
    **INSTITUTION_RISK_COLS,
    **POST_LOAN_COLS,
    # Modele girmeyen yardımcı sütunlar
    ID_COL: "Tanımlayıcı",
    TARGET_COL: "Hedef değişken",
    TERM_COL: "Süzme sütunu (hepsi 36 ay)",
    DATE_COL: "Yalnızca bölme ve hesap yaşı hesabı",
}


def is_leaky(col: str) -> bool:
    """Sütun model girdisi olarak yasaklı mı?"""
    c = col.strip().lower()
    return c in EXCLUDED_FROM_MODEL or c.startswith(POST_LOAN_PREFIXES)


def assert_no_leakage(columns: Iterable[str]) -> None:
    """Model girdisindeki her sütunun beyaz listede olduğunu ve yasaklı olmadığını doğrular."""
    cols = list(columns)
    leaky = [c for c in cols if is_leaky(c)]
    if leaky:
        raise ValueError(f"Sızıntı sütunu model girdisinde: {leaky}")
    # Türetilmiş sütunlara (ör. fico_mean, credit_age_months) izin vermek için
    # yalnızca ham sütunlar beyaz listeyle karşılaştırılır.
    unknown = [c for c in cols if c not in FEATURE_COLS and not c.startswith("feat_")]
    if unknown:
        raise ValueError(
            f"Beyaz listede olmayan sütun(lar): {unknown}. "
            "Yeni sütun eklenecekse önce FEATURE_COLS'a gerekçesiyle eklenmeli."
        )


def single_feature_auc_check(df: pd.DataFrame, target: pd.Series,
                             threshold: float = 0.80) -> pd.DataFrame:
    """Her sayısal sütunun tek başına ROC-AUC'sini hesaplar (yalnızca EĞİTİM kümesinde çalıştırın).

    Kredi sonrası oluşan bir sütun tek başına genellikle 0,80'in üstüne çıkarak kendini ele verir
    (Hafta 5, Bölüm 2.2). Eşiği aşan sütun 'şüpheli' işaretlenir.
    """
    from sklearn.metrics import roc_auc_score

    rows = []
    for col in df.columns:
        x = pd.to_numeric(df[col], errors="coerce")
        mask = x.notna() & target.notna()
        if mask.sum() < 100 or x[mask].nunique() < 2:
            continue
        auc = roc_auc_score(target[mask], x[mask])
        auc = max(auc, 1 - auc)            # yön önemsiz
        rows.append({"column": col, "auc": round(auc, 4), "suspicious": auc >= threshold})
    if not rows:
        return pd.DataFrame(columns=["column", "auc", "suspicious"])
    return pd.DataFrame(rows).sort_values("auc", ascending=False).reset_index(drop=True)
