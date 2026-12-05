"""KrediLens — T4.3 olasılık kalibrasyonu ve model kartı.

Yöntem (Hafta 4 raporu, Bölüm 2.3; CLAUDE.md T4.3):
  - Temel model: kaydedilmiş Pipeline (ön işleme + ağaç modeli). T4.1/T5.1 modelleri ya da T5.2'deki büro
    alanlı model (lgbm_bureau20, varsayılan; T5.2'de ana model oldu).
  - Platt (sigmoid) ve izotonik kalibratör, model dondurularak (FrozenEstimator) YALNIZCA doğrulama A'da
    (Ocak–Haziran 2014) uydurulur. Pipeline'ın decision_function çıktısı logit(p) olduğundan Platt,
    ham skorun log-oranına uydurulur.
  - Değerlendirme doğrulama B'de (Temmuz–Aralık 2014): ROC-AUC, KS, Brier, log kayıp, ECE (eşit genişlikte ve
    eşit sayıda 10 kutu). Farklar için 1.000 eşli yeniden örnekleme.
  - Seçim: B'de Brier'i en düşük kalibratör (eşitlikte log kayıp). Ham model yalnızca karşılaştırma içindir.
  - Dosyaya konan kalibratör A'da uydurulandır (Tunahan kararı): B, sonraki doğrulama hesapları için dış veri kalır.
  - Eşikler bu görevde seçilmez (T5.3).
Test kümesi açılmaz.

Kullanım:
    python -m src.models.calibrate [--model lgbm_bureau20] [--n-boot 1000]
"""
from __future__ import annotations

import argparse
import hashlib
import json
from datetime import date
from pathlib import Path

import joblib
import lightgbm as lgb
import matplotlib.pyplot as plt
import numpy as np
import pandas as pd
import sklearn
import xgboost as xgb
from sklearn.calibration import CalibratedClassifierCV
from sklearn.frozen import FrozenEstimator

from src.data.leakage import BASE_FEATURE_COLS
from src.evaluation.metrics import (
    brier, ece, evaluate, log_loss, paired_bootstrap_diff, reliability_table,
)
from src.models.preprocessing import load_split, split_valid_ab
from src.models.train_gbm import (   # train_gbm içe aktarılınca ortak şekil stili de yüklenir
    ART_DIR, FIG_DIR, INK2, MUTED, RANDOM_STATE, REPORTS, TAB_DIR, TR_AXIS, git_commit, tr_num,
)

METHODS = {"platt": "sigmoid", "isotonic": "isotonic"}
VARIANT_LABELS = {"raw": "Ham (kalibrasyonsuz)", "platt": "Platt (A'da uydurulmuş)",
                  "isotonic": "İzotonik (A'da uydurulmuş)"}
VARIANT_COLORS = {"raw": "#898781", "platt": "#2a78d6", "isotonic": "#eb6834"}
GBM_METRICS_PATH = REPORTS / "gbm_metrics.json"
TUNED_METRICS_PATH = REPORTS / "tuned_metrics.json"
BUREAU_METRICS_PATH = REPORTS / "bureau_metrics.json"
METRICS_SOURCES = [GBM_METRICS_PATH, TUNED_METRICS_PATH, BUREAU_METRICS_PATH]   # T4.1, T5.1, T5.2 modelleri
MODEL_CARD_MD = REPORTS.parent / "docs" / "model_karti.md"
MODEL_CARD_JSON = ART_DIR / "model_card.json"
SANITY_TOL = 1e-6   # yüklenen modelin B ROC-AUC'si T4.1 kaydıyla bu kadar uyuşmalı


# ---------------------------------------------------------------------------
# Kalibrasyon
# ---------------------------------------------------------------------------
def fit_calibrator(model, X_fit, y_fit, method: str) -> CalibratedClassifierCV:
    """Modeli dondurup yalnızca verilen veride (A) kalibratör uydurur. Model yeniden eğitilmez."""
    cal = CalibratedClassifierCV(FrozenEstimator(model), method=method)
    cal.fit(X_fit, y_fit)
    if len(cal.calibrated_classifiers_) != 1:      # dondurulmuş modelde tek kalibratör beklenir
        raise RuntimeError("Beklenmeyen kalibratör sayısı: "
                           f"{len(cal.calibrated_classifiers_)} (FrozenEstimator ile 1 olmalı)")
    return cal


def select_variant(metrics_b: dict[str, dict], candidates=("platt", "isotonic")) -> str:
    """B'de Brier'i en düşük adayı seçer; eşitlikte log kayıp."""
    return min(candidates, key=lambda k: (metrics_b[k]["brier"], metrics_b[k]["log_loss"]))


def check_against_t41(name: str, auc_b: float) -> dict:
    """Yüklenen model dosyasının eğitim betiğinin (T4.1 ya da T5.1) ölçtüğü modelle aynı olduğunu
    B ROC-AUC'sinden denetler."""
    for src in METRICS_SOURCES:
        if not src.exists():
            continue
        rec = json.loads(src.read_text(encoding="utf-8"))
        ref = rec.get("metrics", {}).get(name, {}).get("valid_B", {}).get("roc_auc")
        if ref is None:
            continue
        if abs(ref - auc_b) > SANITY_TOL:
            raise RuntimeError(f"{name}: yüklenen modelin B ROC-AUC'si ({auc_b:.6f}) {src.name} kaydıyla "
                               f"({ref:.6f}) uyuşmuyor; model dosyası değişmiş olabilir.")
        return {"checked": True, "source": src.name, "recorded_valid_B_roc_auc": ref, "recomputed": auc_b,
                "tolerance": SANITY_TOL}
    return {"checked": False, "reason": f"{name} ölçüt dosyalarında bulunamadı"}


def tuning_summary_note() -> str:
    """T5.1 sonucunu (varsa) model kartı için tek cümleyle özetler; sayılar tuned_metrics.json'dan."""
    if not TUNED_METRICS_PATH.exists():
        return "Optuna araması (T4.2 betiği) henüz koşulmadı; koşu T5.1'de."
    t = json.loads(TUNED_METRICS_PATH.read_text(encoding="utf-8"))
    mm = t["main_model"]
    parts = []
    for n, d in t.get("valid_B_paired_diff_tuned_vs_t41", {}).items():
        r = d["roc_auc"]
        parts.append(f"`{n}` − T4.1 karşılığı {tr_num(r['diff'], 4)} [{tr_num(r['ci_low'], 4)}; "
                     f"{tr_num(r['ci_high'], 4)}]")
    trials = t.get("setup", {}).get("tuning_summary", "reports/tuning/tuning_summary.json")
    return (f"T5.1 Optuna araması (model başına 10 deneme; `{trials}`) koşuldu. B ROC-AUC farkları: "
            f"{'; '.join(parts)}. Kural (ayarlı model ancak %95 alt uç > 0 ise geçer) sonucu ana model: "
            f"`{mm['selected']}`{' (değişmedi)' if not mm['changed'] else ' (değişti)'}. "
            "Kaynak: `reports/tuned_metrics.json`.")


def model_input_columns(model) -> list[str]:
    """Kaydedilmiş Pipeline'ın beklediği ham girdi sütunları (issue_d hariç; yalnızca hesap yaşı için kullanılır).
    Eski (T4.1) dosyalarda extra_cols yoksa temel 13 sütun döner."""
    try:
        cols = model.named_steps["pre"].named_steps["derive"].required_columns()
    except (AttributeError, KeyError):
        return list(BASE_FEATURE_COLS)
    return [c for c in cols if c != "issue_d"]


def bureau_summary_note(model_name: str) -> str | None:
    """T5.2 sonucunu (model T5.2'den geliyorsa) model kartı için özetler; sayılar bureau_metrics.json'dan."""
    if not BUREAU_METRICS_PATH.exists():
        return None
    t = json.loads(BUREAU_METRICS_PATH.read_text(encoding="utf-8"))
    d = t.get("valid_B_paired_diff_vs_current_main", {}).get(model_name)
    if d is None:
        return None
    r, mm = d["roc_auc"], t["main_model"]
    return (f"T5.2: büro alanları eklenmiş model ile önceki ana model (`{mm['current']}`, 13 değişken) B'de eşli "
            f"yeniden örneklemeyle karşılaştırıldı: ROC-AUC farkı {tr_num(r['diff'], 4)} [{tr_num(r['ci_low'], 4)}; "
            f"{tr_num(r['ci_high'], 4)}]. Kural (%95 alt uç > 0) sonucu ana model: `{mm['selected']}`. "
            "Değişken kümesi A'da seçilip B'de teyit edildi (`reports/features/feature_decision.json`). "
            "Kaynak: `reports/bureau_metrics.json`.")


def file_sha256(path: Path) -> str:
    h = hashlib.sha256()
    with open(path, "rb") as f:
        for chunk in iter(lambda: f.read(1 << 20), b""):
            h.update(chunk)
    return h.hexdigest()


# ---------------------------------------------------------------------------
# Şekil
# ---------------------------------------------------------------------------
def plot_reliability(rel: pd.DataFrame, p_raw: np.ndarray, observed_rate: float, path: Path) -> None:
    fig, (ax, axh) = plt.subplots(2, 1, figsize=(6.6, 7.6), height_ratios=[3, 1.1], sharex=True)
    hi = float(max(rel["mean_pred"].max(), rel["observed"].max()) * 1.1)
    ax.plot([0, hi], [0, hi], color=MUTED, ls="--", lw=1, label="Mükemmel kalibrasyon")
    for v in ["raw", "platt", "isotonic"]:
        d = rel[rel["variant"] == v]
        ax.plot(d["mean_pred"], d["observed"], marker="o", ms=4, lw=1.6, color=VARIANT_COLORS[v],
                label=VARIANT_LABELS[v])
    ax.axhline(observed_rate, color=INK2, lw=0.8, ls=":")
    ax.text(hi * 0.02, observed_rate, f" B batık oranı %{tr_num(observed_rate * 100, 1)}", fontsize=8,
            color=INK2, va="bottom")
    ax.set_xlim(0, hi); ax.set_ylim(0, hi)
    ax.yaxis.set_major_formatter(TR_AXIS)
    ax.set_ylabel("Gözlenen batık oranı")
    ax.set_title("Güvenilirlik eğrisi — doğrulama B (Tem–Ara 2014)")
    ax.legend(loc="upper left", title="Eşit sayıda 10 kutu", title_fontsize=8)

    axh.hist(p_raw, bins=60, range=(0, hi), color=VARIANT_COLORS["raw"], alpha=0.8)
    axh.set_ylabel("Başvuru sayısı")
    axh.set_xlabel("Tahmin edilen batık olasılığı")
    axh.xaxis.set_major_formatter(TR_AXIS)
    axh.set_title("Ham tahmin dağılımı (B)", fontsize=10)
    fig.tight_layout()
    fig.savefig(path, dpi=150, bbox_inches="tight"); plt.close(fig)


# ---------------------------------------------------------------------------
# Model kartı (Markdown; tüm sayılar calibration_metrics.json'dan)
# ---------------------------------------------------------------------------
def _f(v: float, nd: int = 4) -> str:
    return tr_num(v, nd)


def _int(v: int) -> str:
    return f"{int(v):,}".replace(",", ".")


def _pct(v: float, nd: int = 2) -> str:
    return "%" + tr_num(v * 100, nd)


def _ci(d: dict, nd: int = 5) -> str:
    return f"{tr_num(d['diff'], nd)} [{tr_num(d['ci_low'], nd)}; {tr_num(d['ci_high'], nd)}]"


def render_model_card(rep: dict) -> str:
    base, sel = rep["base_model"], rep["selected"]
    gbm = rep["base_model_info"]
    mb, ma = rep["metrics"]["valid_B"], rep["metrics"]["valid_A"]
    diffs = rep["valid_B_paired_diff"]
    rows = "\n".join(
        f"| {VARIANT_LABELS[v]} | {_f(mb[v]['roc_auc'])} | {_f(mb[v]['ks'])} | {_f(mb[v]['brier'], 5)} | "
        f"{_f(mb[v]['log_loss'], 5)} | {_f(mb[v]['ece'], 4)} | {_f(mb[v]['ece_quantile'], 4)} | "
        f"{_f(mb[v]['mean_pred'])} |"
        for v in ["raw", "platt", "isotonic"])
    params = ", ".join(f"{k}={v}" for k, v in (gbm.get("params") or {}).items())
    v = rep["versions"]
    return f"""# KrediLens model kartı

> Bu dosya `python -m src.models.calibrate` tarafından üretilir; elle düzenlemeyin. Tüm sayıların kaynağı
> `reports/calibration_metrics.json` ve temel modelin ölçüt dosyasıdır (`{gbm.get('metrics_file', 'reports/gbm_metrics.json')}`).
> Son üretim: {rep['generated_on']} · git commit `{rep['git_commit']}`

## 1. Özet
| Alan | Değer |
|---|---|
| Model sürümü (dosya adı) | `{rep['model_version']}` |
| Model dosyası | `{rep['model_file']}` (git'e girmez) |
| SHA-256 | `{rep['model_sha256']}` |
| Temel model | `{base}` ({gbm.get('source', 'T4.1')}) |
| Kalibrasyon | {VARIANT_LABELS[sel]}; uydurma kümesi: doğrulama A (Oca–Haz 2014) |
| Risk eşikleri | **Henüz yok** — T5.3'te net kâr eğrisinden seçilecek |
| Test kümesi | Açılmadı |

## 2. Amaç ve kapsam
Lending Club 36 aylık kredi başvurularında, yalnızca başvuru anında bilinen bilgilerle batık (Charged Off)
olasılığı üretir. Çıktı kalibre olasılıktır; Düşük / Orta / Yüksek risk grupları T5.3'te belirlenecek eşiklerle
bu olasılıktan türetilecektir. Ders projesidir; gerçek kredi kararında kullanılmak üzere doğrulanmamıştır.

## 3. Veri
| Küme | Dönem | Kayıt | Batık oranı | Kullanım |
|---|---|---|---|---|
| Eğitim | 2007–2013 | {_int(rep['data']['n_train'])} | {_pct(rep['data']['train_positive_rate'])} | ön işleme ve model uydurma |
| Doğrulama A | Oca–Haz 2014 | {_int(rep['data']['n_valid_A'])} | {_pct(ma['raw']['positive_rate'])} | erken durdurma, kalibratör uydurma |
| Doğrulama B | Tem–Ara 2014 | {_int(rep['data']['n_valid_B'])} | {_pct(mb['raw']['positive_rate'])} | kalibrasyon değerlendirme ve seçimi |
| Test | 2015 | — | — | kilitli (dönem sonu, T8.1) |

Girdiler ({len(rep['feature_cols'])} ham sütun, modelin ön işleme adımından okunur; ayrıca hesap yaşı için `issue_d`):
{', '.join(f'`{c}`' for c in rep['feature_cols'])}.
`grade`, `sub_grade`, `int_rate`, `installment` ve kredi sonrası sütunlar modele girmez.

## 4. Model
- Ön işleme: T3.1 hattı (`src/models/preprocessing.py`), ölçekleme kapalı; parametreler yalnızca eğitimden.{rep['preprocessing_note']}
- Sınıflandırıcı: `{base}`, {'Optuna ile seçilmiş' if gbm.get('source') == 'T5.1' else 'T4.1 sabit'} parametreler ({params}); ağaç sayısı {gbm.get('n_trees')} (A'da erken durdurma).
- LightGBM ağırlıksız yapı, T4.1'de dört ağaç modeli arasından **doğrulama B ROC-AUC'sine göre** aday
  seçilmiştir; B bu açıdan seçime girmiştir.
- {rep['tuning_note']}{chr(10) + '- ' + rep['bureau_note'] if rep.get('bureau_note') else ''}

## 5. Kalibrasyon sonuçları (doğrulama B, {_int(rep['data']['n_valid_B'])} kayıt)
| Olasılık | ROC-AUC | KS | Brier | Log kayıp | ECE (eşit genişlik) | ECE (eşit sayı) | Ort. tahmin |
|---|---|---|---|---|---|---|---|
{rows}

Gözlenen batık oranı (B): {_pct(mb['raw']['positive_rate'])}.

Eşli yeniden örnekleme ({rep['setup']['n_boot']} örneklem) ile B'de farklar, fark [%95 aralık]:
- Brier, Platt − ham: {_ci(diffs['platt_vs_raw']['brier'], 6)}
- Brier, izotonik − ham: {_ci(diffs['isotonic_vs_raw']['brier'], 6)}
- Brier, Platt − izotonik: {_ci(diffs['platt_vs_isotonic']['brier'], 6)}
- Log kayıp, Platt − ham: {_ci(diffs['platt_vs_raw']['log_loss'], 6)}
- ECE (eşit genişlik), Platt − ham: {_ci(diffs['platt_vs_raw']['ece'], 4)}

Seçim kuralı: B'de Brier'i en düşük kalibratör (eşitlikte log kayıp) → **{VARIANT_LABELS[sel]}**.
Güvenilirlik eğrisi: `reports/figures/reliability.png`.

## 6. Sınırlamalar ve notlar
{chr(10).join('- ' + n for n in rep['notes'])}

## 7. Yazılım sürümleri
Model bu sürümlerle kaydedildi; joblib dosyası sürüme duyarlıdır, arka uçta aynı sürümler kullanılmalıdır:
scikit-learn {v['sklearn']}, LightGBM {v['lightgbm']}, XGBoost {v['xgboost']}, pandas {v['pandas']},
NumPy {v['numpy']}, joblib {v['joblib']}.
"""


# ---------------------------------------------------------------------------
# Ana akış
# ---------------------------------------------------------------------------
def main(model_name: str, n_boot: int) -> None:
    for d in (FIG_DIR, TAB_DIR, ART_DIR, MODEL_CARD_MD.parent):
        d.mkdir(parents=True, exist_ok=True)
    base_path = ART_DIR / f"{model_name}.joblib"
    if not base_path.exists():
        raise FileNotFoundError(f"{base_path} yok; önce modeli eğiten betiği (train_gbm / train_bureau) çalıştırın.")

    X_tr, y_tr = load_split("train")               # yalnızca boyut ve batık oranı için
    X_va, y_va = load_split("valid")
    X_a, y_a, X_b, y_b = split_valid_ab(X_va, y_va)
    del X_tr

    model = joblib.load(base_path)
    probs = {"raw": {"valid_A": model.predict_proba(X_a)[:, 1], "valid_B": model.predict_proba(X_b)[:, 1]}}
    sanity = check_against_t41(model_name, evaluate(y_b, probs["raw"]["valid_B"])["roc_auc"])

    calibrators = {}
    for key, method in METHODS.items():
        calibrators[key] = fit_calibrator(model, X_a, y_a, method)     # yalnızca A
        probs[key] = {"valid_A": calibrators[key].predict_proba(X_a)[:, 1],
                      "valid_B": calibrators[key].predict_proba(X_b)[:, 1]}

    # --- Ölçütler ------------------------------------------------------------
    sets = {"valid_A": y_a, "valid_B": y_b}
    metrics = {s: {} for s in sets}
    for s, y in sets.items():
        for v, p in probs.items():
            m = evaluate(y, p[s])
            m["ece_quantile"] = ece(y, p[s], strategy="quantile")
            m["mean_pred_over_observed"] = m["mean_pred"] / m["positive_rate"]
            metrics[s][v] = m
    comp = pd.DataFrame([{"set": s, "variant": v, **m} for s in metrics for v, m in metrics[s].items()])
    comp.to_csv(TAB_DIR / "calibration_comparison.csv", index=False, encoding="utf-8")

    rel = pd.concat([reliability_table(y_b, probs[v]["valid_B"], 10, "quantile").assign(variant=v)
                     for v in probs], ignore_index=True)
    rel.to_csv(TAB_DIR / "reliability_B.csv", index=False, encoding="utf-8")

    fns = {"brier": brier, "log_loss": log_loss, "ece": ece}
    pairs = {"platt_vs_raw": ("platt", "raw"), "isotonic_vs_raw": ("isotonic", "raw"),
             "platt_vs_isotonic": ("platt", "isotonic")}
    diffs = {k: paired_bootstrap_diff(y_b, probs[a]["valid_B"], probs[b]["valid_B"], fns,
                                      n_boot=n_boot, random_state=RANDOM_STATE)
             for k, (a, b) in pairs.items()}

    selected = select_variant(metrics["valid_B"])

    # --- Model dosyası ve kart ---------------------------------------------------
    version = f"{model_name}_{selected}"
    out_path = ART_DIR / f"{version}.joblib"
    joblib.dump(calibrators[selected], out_path)
    sha = file_sha256(out_path)
    reloaded = joblib.load(out_path)               # kaydedilen dosya aynı olasılıkları vermeli
    if not np.allclose(reloaded.predict_proba(X_b.head(500))[:, 1], probs[selected]["valid_B"][:500]):
        raise RuntimeError("Kaydedilen model dosyası farklı olasılık üretiyor")

    plot_reliability(rel, probs["raw"]["valid_B"], float(y_b.mean()), FIG_DIR / "reliability.png")

    gbm_info = {}
    for src in METRICS_SOURCES:
        if src.exists():
            found = json.loads(src.read_text(encoding="utf-8")).get("models", {}).get(model_name) or {}
            gbm_info = {**found, **gbm_info}       # önceki (ayrıntılı) kaynağın alanları korunur
    for src in METRICS_SOURCES:                    # temel modelin ölçüldüğü dosya (kart başlığı için)
        if src.exists() and model_name in json.loads(src.read_text(encoding="utf-8")).get("metrics", {}):
            gbm_info.setdefault("metrics_file", f"reports/{src.name}")
    tuning_note = tuning_summary_note()
    bureau_note = bureau_summary_note(model_name)
    input_cols = model_input_columns(model)
    extra = [c for c in input_cols if c not in BASE_FEATURE_COLS]
    preprocessing_note = (f" Büro alanları ({len(extra)}): eğitim medyanıyla doldurma + eksiklik göstergesi; "
                          "2012 ortasından önceki eğitim kredilerinde bu alanlar kayıtlı değildir." if extra else "")

    mb = metrics["valid_B"]
    notes = [
        "Kalibratör yalnızca doğrulama A'da uydurulmuştur; B, eşik seçimi (T5.3) ve kararlılık (T7.1) için dış "
        "veri olarak kalır.",
        f"Zaman kayması: batık oranı A'da {_pct(metrics['valid_A']['raw']['positive_rate'])}, B'de "
        f"{_pct(mb['raw']['positive_rate'])}. A'da uydurulan kalibratörün B'deki ortalama tahmini "
        f"{_f(mb[selected]['mean_pred'])}; gözlenen orana oranı {_f(mb[selected]['mean_pred_over_observed'], 3)}. "
        "2015 test kümesinde benzer bir kayma beklenmelidir.",
        "Platt dönüşümü tekdüze olduğundan ROC-AUC ve KS'yi değiştirmez; izotonik basamaklı olduğundan bağlar "
        "nedeniyle ROC-AUC'de çok küçük sapma olabilir.",
        "Ağırlıksız model olasılıkları zaten gerçek batık oranına yakın ürettiği için kalibrasyonun etkisi küçüktür; "
        "farkların güven aralıkları Bölüm 5'tedir.",
        "Gerekçeler (SHAP) arka uçta kalibratörün içindeki ham ağaç modelinden, log-oran ölçeğinde hesaplanır.",
        "Eşikler bu sürümde yoktur; arka uç model kartında eşik bulamazsa geçici eşiklerle çalışır.",
        "ECE farkının yeniden örnekleme aralığı yaklaşıktır: ECE kutulamaya dayalı, yanlı bir ölçüttür.",
    ]
    # Anlamlılık notları (güven aralığına göre; sayılar değişirse metin de değişir)
    other = "isotonic" if selected == "platt" else "platt"
    pair = "platt_vs_isotonic"
    d_sel = diffs[pair]["brier"]
    if d_sel["ci_low"] <= 0 <= d_sel["ci_high"]:
        notes.append(f"{VARIANT_LABELS[selected]} ile {VARIANT_LABELS[other]} arasındaki Brier farkının %95 "
                     "aralığı sıfırı içerir; iki yöntem B'de istatistiksel olarak ayırt edilemez. Seçim önceden "
                     "konan kurala (en düşük Brier) göre yapılmıştır.")
    d_raw = diffs[f"{selected}_vs_raw"]["brier"]
    if d_raw["ci_high"] < 0:
        notes.append(f"Seçilen kalibratörün hama göre Brier kazancı istatistiksel olarak anlamlıdır ancak "
                     f"büyüklüğü çok küçüktür ({tr_num(d_raw['diff'], 6)}; ham Brier "
                     f"{_f(mb['raw']['brier'], 5)}).")
    else:
        notes.append("Seçilen kalibratörün hama göre Brier farkının %95 aralığı sıfırı içerir; kalibrasyonun "
                     "Brier'e katkısı B'de gösterilemedi.")

    rep = {
        "task": "T4.3 Kalibrasyon",
        "git_commit": git_commit(),
        "generated_on": date.today().isoformat(),
        "versions": {"sklearn": sklearn.__version__, "lightgbm": lgb.__version__, "xgboost": xgb.__version__,
                     "pandas": pd.__version__, "numpy": np.__version__, "joblib": joblib.__version__},
        "data": {"n_train": len(y_tr), "train_positive_rate": float(y_tr.mean()), "n_valid_A": len(y_a),
                 "n_valid_B": len(y_b), "valid_A": "Ocak–Haziran 2014 (kalibratör uydurma)",
                 "valid_B": "Temmuz–Aralık 2014 (değerlendirme ve seçim)", "test_set_opened": False},
        "setup": {"methods": METHODS, "fit_set": "valid_A", "eval_set": "valid_B",
                  "selection_rule": "valid_B Brier en düşük (eşitlikte log kayıp); adaylar: platt, isotonic",
                  "ece_bins": 10, "ece_strategies": ["uniform", "quantile"], "n_boot": n_boot,
                  "random_state": RANDOM_STATE, "deployed_calibrator_fit_set": "valid_A"},
        "base_model": model_name,
        "base_model_file": f"models/artifacts/{model_name}.joblib",
        "base_model_info": gbm_info,
        "tuning_note": tuning_note,
        "bureau_note": bureau_note,
        "preprocessing_note": preprocessing_note,
        "base_model_sanity_check": sanity,
        "metrics": metrics,
        "valid_B_paired_diff": diffs,
        "selected": selected,
        "model_version": version,
        "model_file": f"models/artifacts/{version}.joblib",
        "model_sha256": sha,
        "feature_cols": input_cols,
        "notes": notes,
        "outputs": {"comparison": "reports/tables/calibration_comparison.csv",
                    "reliability_table": "reports/tables/reliability_B.csv",
                    "figure": "reports/figures/reliability.png",
                    "model_card": "docs/model_karti.md",
                    "model_card_json": "models/artifacts/model_card.json"},
    }
    (REPORTS / "calibration_metrics.json").write_text(json.dumps(rep, indent=2, ensure_ascii=False),
                                                      encoding="utf-8")

    # Arka ucun okuduğu kart (Dila'nın biçimi). Eşik anahtarı T5.3'e kadar bilerek yok.
    card = {"model_version": version, "model_file": rep["model_file"], "model_sha256": sha,
            "base_model": model_name, "calibration": {"method": selected, "fit_set": "valid_A"},
            "versions": rep["versions"], "thresholds_status": "T5.3'te belirlenecek",
            "n_input_columns": len(input_cols), "input_columns": input_cols, "date_column": "issue_d",
            "metrics_file": "reports/calibration_metrics.json", "git_commit": rep["git_commit"],
            "test_set_opened": False}
    MODEL_CARD_JSON.write_text(json.dumps(card, indent=2, ensure_ascii=False), encoding="utf-8")
    MODEL_CARD_MD.write_text(render_model_card(rep), encoding="utf-8")

    print("Doğrulama B (Tem–Ara 2014):")
    print(comp[comp["set"] == "valid_B"].set_index("variant")[
        ["roc_auc", "ks", "brier", "log_loss", "ece", "ece_quantile", "mean_pred", "positive_rate"]
    ].round(5).to_string())
    for k, d in diffs.items():
        b = d["brier"]
        print(f"Brier {k:18s} {b['diff']:+.6f}  %95 [{b['ci_low']:+.6f}, {b['ci_high']:+.6f}]")
    print(f"Seçilen: {selected} -> {out_path.name}  (SHA-256 {sha[:12]}…)")


if __name__ == "__main__":
    ap = argparse.ArgumentParser(description="KrediLens T4.3 kalibrasyon")
    ap.add_argument("--model", default="lgbm_bureau20", help="models/artifacts altındaki temel model adı")
    ap.add_argument("--n-boot", type=int, default=1000)
    a = ap.parse_args()
    main(a.model, a.n_boot)
