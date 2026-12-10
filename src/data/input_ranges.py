"""KrediLens — T7.4 girdi sınırları tablosu (Tunahan'ın kısmı: yalnızca tablo; arka uca uygulamak Dila'nın işi).

Yöntem (Hafta 7 raporu 2.3'ten yalnızca yöntem alındı; rapordaki sayılar kullanılmadı):
  - Katı sınır (mantıksal olarak olanaksız değer -> 422) arka uç şemasının kararıdır; bu tablo onu belirlemez,
    karşılaştırma için eğitimdeki en küçük / en büyük değeri verir.
  - Makul aralık = EĞİTİM kümesinin (2007–2013) %0,1 – %99,9 dilimleri. Değer bu aralığın dışındaysa
    (x < warn_below ya da x > warn_above) istek kabul edilir, yanıta "eğitim aralığı dışında" uyarısı eklenir.
  - Tamsayı değerli alanlarda (eğitimde bütün değerler tam sayıysa) sınırlar dışa yuvarlanır: alt sınır aşağı,
    üst sınır yukarı. Eksik değerler dilim hesabına girmez; eksik oranı ayrıca yazılır. Boş bırakmak uyarı değildir.
  - Kategorik alanlar: eğitimde görülen seviyeler (modelin gördüğü biçimde: NONE/ANY -> OTHER). Eğitimde
    DEFAULT_MIN_FREQUENCY'den az kaydı olan seviyeler modelde tek "infrequent" sütununda birleşir; bunlar ve
    eğitimde hiç görülmemiş seviyeler uyarı adayıdır.
  - Alanlar API biriminde ve şemadaki adlarla verilir: emp_length yıl (0–10), earliest_cr_line yerine hesap yaşı
    (ay; arka uçta application_date ile hesaplanır). Ek olarak iki türetilmiş değişken: FICO ortalaması, tutar/gelir.
  - Doğrulama kümesi (2014) hiçbir seçime girmez; yalnızca kaç kaydın uyarı alacağını göstermek için kullanılır.
Test kümesi açılmaz: veri yalnızca load_split("train") ve load_split("valid") ile okunur. Model yüklenmez.

Kullanım:
    python -m src.data.input_ranges
"""
from __future__ import annotations

import argparse
import json
from datetime import date
from pathlib import Path

import numpy as np
import pandas as pd

from src.data.leakage import BASE_FEATURE_COLS, BUREAU_FEATURE_COLS, CANDIDATE_COLS
from src.models.preprocessing import (
    CLIP_QUANTILE, DEFAULT_MIN_FREQUENCY, PROJECT_ROOT, SPLIT_PATHS, FeatureDeriver, load_split,
)
from src.models.train_gbm import REPORTS, TAB_DIR, git_commit

WARN_LOW_Q, WARN_HIGH_Q = 0.001, 0.999
QUANTILES = {"q001": 0.001, "q01": 0.01, "q50": 0.50, "q99": 0.99, "q999": 0.999}
FLOAT_DIGITS = 4
OUT_JSON = REPORTS / "input_ranges.json"
OUT_CSV = TAB_DIR / "input_ranges.csv"

# (API adı, FeatureDeriver çıktısındaki / ham veride kaynak sütun, birim, Türkçe ad)
BASE_NUMERIC = [
    ("loan_amnt", "loan_amnt", "$", "Kredi tutarı"),
    ("annual_inc", "annual_inc", "$", "Yıllık gelir"),
    ("dti", "dti", "%", "Borç/gelir oranı"),
    ("emp_length", "feat_emp_length_num", "yıl", "Çalışma süresi (10 = 10+)"),
    ("fico_range_low", "fico_range_low", "puan", "FICO alt sınırı"),
    ("fico_range_high", "fico_range_high", "puan", "FICO üst sınırı"),
    ("open_acc", "open_acc", "adet", "Açık hesap sayısı"),
    ("delinq_2yrs", "delinq_2yrs", "adet", "Son 2 yılda gecikme"),
    ("revol_util", "revol_util", "%", "Döner kredi kullanımı"),
    ("inq_last_6mths", "inq_last_6mths", "adet", "Son 6 ayda sorgu"),
    ("credit_age_months", "feat_credit_age_months", "ay",
     "Hesap yaşı (earliest_cr_line ile başvuru tarihi arasındaki ay)"),
]
BASE_CATEGORICAL = [
    ("home_ownership", "home_ownership", "Ev sahipliği"),
    ("purpose", "purpose", "Kredi amacı"),
]
DERIVED_NUMERIC = [
    ("fico_mean", "feat_fico_mean", "puan", "FICO ortalaması (türetilmiş)"),
    ("loan_to_income", "feat_loan_to_income", "oran", "Tutar/gelir (türetilmiş)"),
]
_MONEY = {"bc_open_to_buy", "total_bc_limit", "revol_bal", "avg_cur_bal", "tot_hi_cred_lim", "total_rev_hi_lim",
          "total_bal_ex_mort", "total_il_high_credit_limit"}
_PCT = {"bc_util", "percent_bc_gt_75"}
_MONTHS = {"mths_since_recent_bc", "mo_sin_old_il_acct", "mths_since_recent_inq", "mo_sin_old_rev_tl_op",
           "mo_sin_rcnt_tl", "mths_since_last_delinq"}


def _bureau_unit(c: str) -> str:
    return "$" if c in _MONEY else "%" if c in _PCT else "ay" if c in _MONTHS else "adet"


BUREAU_NUMERIC = [(c, c, _bureau_unit(c), CANDIDATE_COLS[c]) for c in BUREAU_FEATURE_COLS]

NUMERIC_SPECS = {
    **{n: {"source": s, "unit": u, "label": lab, "group": "base"} for n, s, u, lab in BASE_NUMERIC},
    **{n: {"source": s, "unit": u, "label": lab, "group": "bureau"} for n, s, u, lab in BUREAU_NUMERIC},
    **{n: {"source": s, "unit": u, "label": lab, "group": "derived"} for n, s, u, lab in DERIVED_NUMERIC},
}
CATEGORICAL_SPECS = {n: {"source": s, "label": lab, "group": "base"} for n, s, lab in BASE_CATEGORICAL}
# API'de 13 temel alan: 11 sayısal (earliest_cr_line hesap yaşı olarak) + 2 kategorik
BASE_API_FIELDS = [n for n, *_ in BASE_NUMERIC] + [n for n, *_ in BASE_CATEGORICAL]
API_FIELDS = BASE_API_FIELDS + list(BUREAU_FEATURE_COLS)          # 33 alan
assert len(BASE_API_FIELDS) == len(BASE_FEATURE_COLS) == 13


# ---------------------------------------------------------------------------
# API birimine çevirme
# ---------------------------------------------------------------------------
def api_frame(X: pd.DataFrame) -> pd.DataFrame:
    """Ham kümeyi (load_split çıktısı) API birimindeki alanlara çevirir. FeatureDeriver veriden parametre öğrenmez."""
    d = FeatureDeriver(extra_cols=tuple(BUREAU_FEATURE_COLS)).fit(X).transform(X)
    out = pd.DataFrame(index=X.index)
    for name, spec in NUMERIC_SPECS.items():
        src = spec["source"]
        col = d[src] if src in d.columns else X[src]          # FICO alt/üst FeatureDeriver çıktısında yok
        out[name] = pd.to_numeric(col, errors="coerce").astype(float)
    for name, spec in CATEGORICAL_SPECS.items():
        out[name] = d[spec["source"]].astype(object)
    return out.reset_index(drop=True)


# ---------------------------------------------------------------------------
# Sınırların öğrenilmesi (YALNIZCA eğitim) ve uygulanması
# ---------------------------------------------------------------------------
def _num(v: float, is_int: bool):
    if v is None or (isinstance(v, float) and np.isnan(v)):
        return None
    return int(v) if is_int else round(float(v), FLOAT_DIGITS)


def fit_numeric(x) -> dict:
    """Tek sayısal alanın aralıkları. Eksikler hesaba girmez; tamsayı alanlarda sınırlar dışa yuvarlanır."""
    x = pd.to_numeric(pd.Series(x), errors="coerce").astype(float)
    obs = x.dropna().to_numpy()
    n, n_missing = len(x), int(x.isna().sum())
    if len(obs) == 0:
        raise ValueError("Alanda hiç gözlenmiş değer yok")
    is_int = bool(np.all(np.mod(obs, 1) == 0))
    q = {k: float(np.quantile(obs, p)) for k, p in QUANTILES.items()}
    lo, hi = float(np.quantile(obs, WARN_LOW_Q)), float(np.quantile(obs, WARN_HIGH_Q))
    if is_int:
        lo, hi = float(np.floor(lo)), float(np.ceil(hi))
    out = {
        "kind": "int" if is_int else "float",
        "n": n, "n_missing": n_missing, "missing_share": n_missing / n if n else None,
        "min": _num(obs.min(), is_int), "max": _num(obs.max(), is_int),
        **{k: round(v, FLOAT_DIGITS) for k, v in q.items()},
        "warn_below": _num(lo, is_int), "warn_above": _num(hi, is_int),
    }
    out["share_outside"] = float(_outside(x, out).mean())
    return out


def fit_categorical(x, min_frequency: int = DEFAULT_MIN_FREQUENCY) -> dict:
    """Kategorik alanın eğitimde görülen seviyeleri; min_frequency altındakiler modelde 'infrequent' olur."""
    counts = pd.Series(x).astype(object).value_counts(dropna=True)
    return {
        "kind": "categorical", "n": int(len(x)), "min_frequency": int(min_frequency),
        "levels": {str(k): int(v) for k, v in sorted(counts.items())},
        "infrequent": sorted(str(k) for k, v in counts.items() if v < min_frequency),
        "rule": "Eğitimde görülmemiş ya da 'infrequent' seviye -> uyarı",
    }


def fit_ranges(train_api: pd.DataFrame, numeric=None, categorical=None,
               min_frequency: int = DEFAULT_MIN_FREQUENCY) -> dict:
    """Aralıkları YALNIZCA verilen (eğitim) çerçeveden öğrenir. Dönüş: {"numeric": {...}, "categorical": {...}}."""
    numeric = list(NUMERIC_SPECS) if numeric is None else list(numeric)
    categorical = list(CATEGORICAL_SPECS) if categorical is None else list(categorical)
    return {
        "numeric": {c: fit_numeric(train_api[c]) for c in numeric},
        "categorical": {c: fit_categorical(train_api[c], min_frequency) for c in categorical},
    }


def _outside(x: pd.Series, r: dict) -> pd.Series:
    x = pd.to_numeric(x, errors="coerce").astype(float)
    return ((x < r["warn_below"]) | (x > r["warn_above"])).fillna(False).astype(bool)


def flag_outside(df: pd.DataFrame, ranges: dict) -> pd.DataFrame:
    """Her alan için uyarı bayrağı (True = eğitim aralığı dışında). Eksik değer uyarı değildir."""
    flags = pd.DataFrame(index=df.index)
    for c, r in ranges["numeric"].items():
        if c in df.columns:
            flags[c] = _outside(df[c], r)
    for c, r in ranges["categorical"].items():
        if c in df.columns:
            ok = set(r["levels"]) - set(r["infrequent"])
            s = df[c]
            flags[c] = s.notna() & ~s.astype(object).astype(str).isin(ok)
    return flags


# ---------------------------------------------------------------------------
# Tablo ve CLI
# ---------------------------------------------------------------------------
def numeric_table(ranges: dict, valid_flags: pd.DataFrame | None = None,
                  valid_api: pd.DataFrame | None = None) -> pd.DataFrame:
    rows = []
    for c, r in ranges["numeric"].items():
        spec = NUMERIC_SPECS.get(c, {})
        row = {"field": c, "group": spec.get("group"), "unit": spec.get("unit"), "label": spec.get("label"),
               **{k: r[k] for k in ["kind", "n", "missing_share", "min", *QUANTILES, "max",
                                    "warn_below", "warn_above"]},
               "train_share_outside": r["share_outside"]}
        if valid_flags is not None:
            row["valid_missing_share"] = float(valid_api[c].isna().mean())
            row["valid_n_outside"] = int(valid_flags[c].sum())
            row["valid_share_outside"] = float(valid_flags[c].mean())
        rows.append(row)
    return pd.DataFrame(rows)


def main(out_json: Path, out_csv: Path) -> None:
    X_tr, _ = load_split("train")
    X_va, _ = load_split("valid")
    tr, va = api_frame(X_tr), api_frame(X_va)

    ranges = fit_ranges(tr)                       # yalnızca eğitim
    f_tr, f_va = flag_outside(tr, ranges), flag_outside(va, ranges)

    sets = {"base_13": BASE_API_FIELDS, "api_33": API_FIELDS, "api_33_plus_derived": list(f_va.columns)}
    any_warn = {k: {"train": float(f_tr[v].any(axis=1).mean()), "valid": float(f_va[v].any(axis=1).mean()),
                    "valid_n": int(f_va[v].any(axis=1).sum())} for k, v in sets.items()}

    for c, r in ranges["numeric"].items():
        r["valid_missing_share"] = float(va[c].isna().mean())
        r["valid_n_outside"] = int(f_va[c].sum())
        r["valid_share_outside"] = float(f_va[c].mean())
        r.update({k: v for k, v in NUMERIC_SPECS[c].items() if k != "source"})
    for c, r in ranges["categorical"].items():
        r["valid_levels"] = {str(k): int(v) for k, v in sorted(va[c].value_counts(dropna=True).items())}
        r["valid_n_flagged"] = int(f_va[c].sum())
        r["valid_share_flagged"] = float(f_va[c].mean())
        r.update({k: v for k, v in CATEGORICAL_SPECS[c].items() if k != "source"})

    clip = float(np.nanquantile(tr["annual_inc"].to_numpy(), CLIP_QUANTILE))
    ranges["numeric"]["annual_inc"]["model_clip_upper"] = clip
    ranges["numeric"]["annual_inc"]["model_clip_note"] = (
        f"Model ön işlemesi yıllık geliri eğitimin %{CLIP_QUANTILE * 100:.0f} diliminde kırpar; bu değerin "
        "üstündeki gelirler modele aynı değer olarak girer (QuantileClipper).")

    report = {
        "task": "T7.4 girdi sınırları (eğitim verisinden makul aralık ve uyarı aralığı)",
        "created": date.today().isoformat(), "git_commit": git_commit(),
        "fit_on": str(SPLIT_PATHS["train"]), "informational_on": str(SPLIT_PATHS["valid"]),
        "n_train": len(tr), "n_valid": len(va),
        "method": {
            "warn_quantiles": [WARN_LOW_Q, WARN_HIGH_Q],
            "rule": "x < warn_below ya da x > warn_above -> uyarı (istek kabul edilir, tahmin üretilir)",
            "integer_rounding": "Eğitimde bütün değerleri tam sayı olan alanlarda alt sınır aşağı, üst sınır "
                                "yukarı yuvarlanır",
            "missing": "Eksikler dilim hesabına girmez; boş bırakılan alan uyarı sayılmaz",
            "quantile_interpolation": "numpy linear",
            "categorical": f"Eğitimde görülmemiş ya da {DEFAULT_MIN_FREQUENCY}'den az kaydı olan seviye "
                           "(modelde 'infrequent') -> uyarı",
            "hard_bounds": "Bu tablo katı (422) sınırları belirlemez; min/max yalnızca karşılaştırma içindir",
            "valid_use": "Doğrulama kümesi hiçbir seçime girmez; yalnızca uyarı payını gösterir",
        },
        "notes_for_backend": [
            "Alan adları ve birimleri backend/app/schemas.py ile aynıdır (API birimi).",
            "credit_age_months: earliest_cr_line ile application_date (boşsa bugün) arasındaki ay farkı; "
            "modeldeki hesapla aynı: (yıl farkı)*12 + (ay farkı).",
            "emp_length yıl olarak (0–10, 10 = 10+); boş değer uyarı değildir.",
            "Büro alanlarında boş değer uyarı değildir; mths_since_last_delinq boşsa 'kayıtlı gecikme yok' demektir.",
            "fico_mean ve loan_to_income türetilmiş değişkenlerdir; arka uç bunları girdiden hesaplayıp "
            "isteğe bağlı olarak denetleyebilir.",
            "home_ownership: NONE/ANY modelde OTHER'a birleşir.",
        ],
        "any_warning_share": any_warn,
        "numeric": ranges["numeric"],
        "categorical": ranges["categorical"],
    }
    out_json.parent.mkdir(parents=True, exist_ok=True)
    out_json.write_text(json.dumps(report, indent=2, ensure_ascii=False), encoding="utf-8")
    out_csv.parent.mkdir(parents=True, exist_ok=True)
    numeric_table(ranges, f_va, va).to_csv(out_csv, index=False, encoding="utf-8")

    print(f"{len(ranges['numeric'])} sayısal + {len(ranges['categorical'])} kategorik alan -> "
          f"{out_json.relative_to(PROJECT_ROOT)}, {out_csv.relative_to(PROJECT_ROOT)}")
    for k, v in any_warn.items():
        print(f"  en az bir uyarı ({k}): eğitim {v['train']:.4%} · doğrulama {v['valid']:.4%} ({v['valid_n']})")


if __name__ == "__main__":
    p = argparse.ArgumentParser(description="KrediLens T7.4 girdi sınırları tablosu")
    p.add_argument("--out-json", default=str(OUT_JSON))
    p.add_argument("--out-csv", default=str(OUT_CSV))
    a = p.parse_args()
    main(Path(a.out_json), Path(a.out_csv))
