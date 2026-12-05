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
BASE_FEATURE_COLS = [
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


# T5.2 ile eklenen 20 kredi raporu alanı (karar: reports/features/feature_decision.json).
# İki kontrol yapıldı: (a) Lending Club veri sözlüğüne göre başvuru anında çekilen kredi raporundan gelir;
# (b) eğitim kümesinde tek başına ROC-AUC < 0,80 (en yüksek 0,578; reports/features/candidate_single_auc_train.csv).
# Not: bu alanlar 2012 ortasından önceki kredilerde kayıtlı değildir; eksik değerler eğitim medyanıyla doldurulur
# ve eksiklik göstergesi eklenir (src/models/preprocessing.py).
BUREAU_FEATURE_COLS = [
    "acc_open_past_24mths",        # son 24 ayda açılan hesap
    "bc_open_to_buy",              # kredi kartlarında kullanılabilir limit
    "mths_since_recent_bc",        # en yeni kredi kartından bu yana geçen ay
    "total_bc_limit",              # toplam kredi kartı limiti
    "revol_bal",                   # toplam döner kredi bakiyesi
    "bc_util",                     # kredi kartı kullanım oranı
    "avg_cur_bal",                 # hesap başına ortalama bakiye
    "mo_sin_old_il_acct",          # en eski taksitli hesabın yaşı (ay)
    "tot_hi_cred_lim",             # toplam kredi limiti
    "mths_since_recent_inq",       # son sorgudan bu yana geçen ay
    "mo_sin_old_rev_tl_op",        # en eski döner hesabın yaşı (ay)
    "num_tl_op_past_12m",          # son 12 ayda açılan hesap
    "total_acc",                   # toplam hesap sayısı
    "num_il_tl",                   # taksitli hesap sayısı
    "mo_sin_rcnt_tl",              # en yeni hesabın yaşı (ay)
    "total_rev_hi_lim",            # toplam döner kredi limiti
    "total_bal_ex_mort",           # konut kredisi hariç toplam bakiye
    "total_il_high_credit_limit",  # taksitli kredilerin toplam limiti
    "percent_bc_gt_75",            # kullanımı %75'i aşan kart payı
    "mths_since_last_delinq",      # son gecikmeden bu yana geçen ay (eksik = hiç gecikme yok)
]

# Beyaz liste: modele girebilecek tüm ham sütunlar. Her model dosyası hangi alt kümeyi kullandığını kendi içinde
# saklar (FeatureDeriver.extra_cols); 13 sütunlu eski modeller BASE_FEATURE_COLS ile çalışmaya devam eder.
FEATURE_COLS = [*BASE_FEATURE_COLS, *BUREAU_FEATURE_COLS]

READ_COLS = [ID_COL, TERM_COL, DATE_COL, TARGET_COL, BENCHMARK_COL, *FEATURE_COLS]

# ---------------------------------------------------------------------------
# T5.2 aday değişkenler: başvuru anında çekilen kredi raporundan gelen alanlar (Lending Club veri sözlüğü).
# Henüz model girdisi DEĞİLDİR; yalnızca src/models/feature_selection.py denemelerinde kullanılır.
# Benimsenen adaylar gerekçesiyle FEATURE_COLS'a taşınır (arka uç şeması da değişir -> Dila'ya haber).
# ---------------------------------------------------------------------------
CANDIDATE_GROUPS = {
    # Tüm yıllarda kayıtlı temel kredi geçmişi alanları
    "history": {
        "total_acc": "Kredi dosyasındaki toplam hesap sayısı",
        "revol_bal": "Toplam döner kredi bakiyesi",
        "pub_rec": "Olumsuz kamu kaydı sayısı",
        "pub_rec_bankruptcies": "Kamu kaydı: iflas sayısı",
        "tax_liens": "Vergi haczi sayısı",
        "mths_since_last_delinq": "Son gecikmeden bu yana geçen ay (eksik = hiç gecikme yok)",
        "mths_since_last_record": "Son kamu kaydından bu yana geçen ay (eksik = kayıt yok)",
        "mths_since_last_major_derog": "Son 90+ gün gecikmeden bu yana geçen ay",
        "collections_12_mths_ex_med": "Son 12 ayda tahsilata düşen hesap (tıbbi hariç)",
        "acc_now_delinq": "Şu an gecikmede olan hesap sayısı",
        "delinq_amnt": "Gecikmedeki toplam tutar",
        "chargeoff_within_12_mths": "Son 12 ayda zarar yazılan hesap",
    },
    # Genişletilmiş büro özetleri (Lending Club bunları sonradan kaydetmeye başladı; eski yıllarda eksik)
    "bureau": {
        "tot_coll_amt": "Tahsilattaki toplam tutar",
        "tot_cur_bal": "Tüm hesapların güncel toplam bakiyesi",
        "total_rev_hi_lim": "Toplam döner kredi limiti",
        "tot_hi_cred_lim": "Toplam kredi limiti",
        "total_bal_ex_mort": "Konut kredisi hariç toplam bakiye",
        "total_bc_limit": "Toplam kredi kartı limiti",
        "total_il_high_credit_limit": "Taksitli kredilerin toplam limiti",
        "avg_cur_bal": "Hesap başına ortalama bakiye",
        "bc_open_to_buy": "Kredi kartlarında kullanılabilir limit",
        "bc_util": "Kredi kartı kullanım oranı",
        "percent_bc_gt_75": "Kullanımı %75'i aşan kart payı",
        "acc_open_past_24mths": "Son 24 ayda açılan hesap",
        "num_tl_op_past_12m": "Son 12 ayda açılan hesap",
        "mo_sin_old_il_acct": "En eski taksitli hesabın yaşı (ay)",
        "mo_sin_old_rev_tl_op": "En eski döner hesabın yaşı (ay)",
        "mo_sin_rcnt_rev_tl_op": "En yeni döner hesabın yaşı (ay)",
        "mo_sin_rcnt_tl": "En yeni hesabın yaşı (ay)",
        "mths_since_recent_bc": "En yeni kredi kartından bu yana geçen ay",
        "mths_since_recent_inq": "Son sorgudan bu yana geçen ay",
        "mths_since_recent_bc_dlq": "Son kart gecikmesinden bu yana geçen ay",
        "mths_since_recent_revol_delinq": "Son döner hesap gecikmesinden bu yana geçen ay",
        "mort_acc": "Konut kredisi hesabı sayısı",
        "num_accts_ever_120_pd": "Hiç 120+ gün gecikmiş hesap sayısı",
        "num_actv_bc_tl": "Aktif kredi kartı sayısı",
        "num_actv_rev_tl": "Aktif döner hesap sayısı",
        "num_bc_sats": "Sorunsuz kredi kartı sayısı",
        "num_bc_tl": "Kredi kartı sayısı",
        "num_il_tl": "Taksitli hesap sayısı",
        "num_op_rev_tl": "Açık döner hesap sayısı",
        "num_rev_accts": "Döner hesap sayısı",
        "num_rev_tl_bal_gt_0": "Bakiyesi olan döner hesap sayısı",
        "num_sats": "Sorunsuz hesap sayısı",
        "num_tl_120dpd_2m": "Son 2 ayda 120+ gün gecikmedeki hesap",
        "num_tl_30dpd": "Şu an 30 gün gecikmedeki hesap",
        "num_tl_90g_dpd_24m": "Son 24 ayda 90+ gün gecikmiş hesap",
        "pct_tl_nvr_dlq": "Hiç gecikmemiş hesap payı",
    },
    # Başvuru formundan gelen kategorik alan
    "state": {
        "addr_state": "Başvuranın eyaleti (beyan)",
    },
}
CANDIDATE_COLS = {c: why for g in CANDIDATE_GROUPS.values() for c, why in g.items()}
CANDIDATE_CATEGORICAL = ["addr_state"]

# Aday OLMAYAN ama başvuru anına ait görünen alanlar ve elenme nedenleri (belgelemek için)
NOT_CANDIDATES = {
    "verification_status": "Gelir doğrulaması Lending Club'ın inceleme sürecinin sonucudur (kurum değerlendirmesi)",
    "initial_list_status": "Kredinin listelenme biçimi kurum kararıdır",
    "funded_amnt": "Onay sonrası fonlanan tutar",
    "application_type": "Ortak başvuru 2015 sonunda başladı; eğitim döneminde yok",
    "annual_inc_joint": "Ortak başvuru alanı; eğitim döneminde yok",
    "dti_joint": "Ortak başvuru alanı; eğitim döneminde yok",
    "verification_status_joint": "Ortak başvuru alanı; eğitim döneminde yok",
    "revol_bal_joint": "Ortak başvuru alanı; eğitim döneminde yok",
    "open_acc_6m": "2015 sonunda eklenen alan; eğitim döneminde yok",
    "open_act_il": "2015 sonunda eklenen alan; eğitim döneminde yok",
    "open_il_12m": "2015 sonunda eklenen alan; eğitim döneminde yok",
    "open_il_24m": "2015 sonunda eklenen alan; eğitim döneminde yok",
    "mths_since_rcnt_il": "2015 sonunda eklenen alan; eğitim döneminde yok",
    "total_bal_il": "2015 sonunda eklenen alan; eğitim döneminde yok",
    "il_util": "2015 sonunda eklenen alan; eğitim döneminde yok",
    "open_rv_12m": "2015 sonunda eklenen alan; eğitim döneminde yok",
    "open_rv_24m": "2015 sonunda eklenen alan; eğitim döneminde yok",
    "max_bal_bc": "2015 sonunda eklenen alan; eğitim döneminde yok",
    "all_util": "2015 sonunda eklenen alan; eğitim döneminde yok",
    "inq_fi": "2015 sonunda eklenen alan; eğitim döneminde yok",
    "total_cu_tl": "2015 sonunda eklenen alan; eğitim döneminde yok",
    "inq_last_12m": "2015 sonunda eklenen alan; eğitim döneminde yok",
    "emp_title": "Serbest metin",
    "desc": "Serbest metin; çoğu kayıtta boş",
    "title": "Serbest metin (amaçla örtüşür)",
    "zip_code": "Çok ince coğrafi bilgi; adillik riski",
    "policy_code": "Sabit değer",
    "disbursement_method": "2017 sonrası alan",
    "member_id": "Tanımlayıcı",
    "url": "Tanımlayıcı",
}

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


def assert_no_leakage(columns: Iterable[str], allow_candidates: bool = False) -> None:
    """Model girdisindeki her sütunun beyaz listede olduğunu ve yasaklı olmadığını doğrular.

    allow_candidates=True yalnızca T5.2 denemeleri içindir: CANDIDATE_COLS'taki ham sütunlara ve
    'cand_' önekli türetilmiş sütunlara da izin verir.
    """
    cols = list(columns)
    leaky = [c for c in cols if is_leaky(c)]
    if leaky:
        raise ValueError(f"Sızıntı sütunu model girdisinde: {leaky}")
    allowed = set(FEATURE_COLS) | (set(CANDIDATE_COLS) if allow_candidates else set())
    prefixes = ("feat_", "cand_") if allow_candidates else ("feat_",)
    # Türetilmiş sütunlara (ör. fico_mean, credit_age_months) izin vermek için
    # yalnızca ham sütunlar beyaz listeyle karşılaştırılır.
    unknown = [c for c in cols if c not in allowed and not c.startswith(prefixes)]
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
