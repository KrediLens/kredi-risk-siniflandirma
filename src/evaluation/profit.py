"""KrediLens — T5.3 net kâr eğrisi, risk eşikleri ve grup tablosu (Tunahan'ın kısmı).

Yöntem (CLAUDE.md T5.3; kararlar 7 Aralık 2026, Tunahan):
  - Model: models/artifacts/model_card.json'daki dosya (lgbm_bureau20_platt; SHA-256 denetlenir).
  - Parasal tutarlar data/benchmark/monetary_{train,valid}.parquet'ten (src/data/eval_columns.py) gelir; model
    kümelerine eklenmez, tahminler alındıktan sonra yalnızca `id` üzerinden birleştirilir.
  - Kâr (her kredi i; a_i = funded_amnt):
        sağlam kredinin geliri  = total_pymnt_i − a_i                 (gerçekleşen; erken kapamayı yansıtır)
        batık kredinin kaybı    = LGD × a_i
        LGD = EĞİTİM kümesindeki batık kredilerde
              Σ[a − total_rec_prncp − recoveries + collection_recovery_fee] / Σ a
              (anapara kaybı; batık kredinin temerrütten önce ödediği faiz gelir sayılmaz, çünkü formülde yalnızca
              sağlam kredilerin faizi gelirdir — Tunahan kararı, 7 Aralık 2026. Doğrulamadaki gerçekleşen değer
              yalnızca karşılaştırma için yazılır.)
        net kâr (1.000 $ başına) = 1000 × [Σ_kabul,sağlam gelir − Σ_kabul,batık LGD·a] / Σ_tüm a
    Kabul kuralı arka uçla aynıdır: p < yüksek eşiği (p ≥ yüksek → Yüksek grup, reddedilir).
  - Eşikler doğrulama B'de (Temmuz–Aralık 2014) seçilir; kalibratör A'da uydurulduğu için A yalnızca bilgi içindir.
      Yüksek eşiği: B'de net kârı en yüksek yapan değer (0,0001 adımlı ızgara; eşitlikte büyük eşik = az red).
      Düşük eşiği: yüksek eşiğinin altında, {p < t} grubunun batık oranını %7'nin altında tutan en büyük değer.
  - Grup kuralı arka uçla aynı: p < düşük → Düşük; düşük ≤ p < yüksek → Orta; p ≥ yüksek → Yüksek.
  - H5 (doğrulamada prova): Yüksek grubun batık oranı / Düşük grubunki ≥ 3.
  - Kurum notu (A–G), aynı red oranında: en kötü nottan (G) başlayarak model red oranına ulaşılana kadar reddedilir;
    sınırdaki not sınıfında orantılı pay (beklenen değer, deterministik). Nokta tahmini; güven aralıkları ve
    DeLong sınaması T6.1'de.
Test kümesi açılmaz.

Kullanım:
    python -m src.evaluation.profit [--no-card]
"""
from __future__ import annotations

import argparse
import json
import re
from datetime import date
from pathlib import Path

import joblib
import matplotlib.pyplot as plt
import numpy as np
import pandas as pd

from src.data.eval_columns import MONETARY_COLS
from src.data.leakage import BENCHMARK_COL, ID_COL, assert_no_leakage
from src.evaluation.grade_benchmark import GRADE_ORDER, load_grade_benchmark
from src.evaluation.metrics import evaluate
from src.models.calibrate import MODEL_CARD_JSON, MODEL_CARD_MD, file_sha256, model_input_columns
from src.models.preprocessing import PROJECT_ROOT, load_split, split_valid_ab
from src.models.train_gbm import (   # ortak şekil stili de yüklenir
    FIG_DIR, INK2, MUTED, REPORTS, TAB_DIR, TR_AXIS, git_commit, tr_num,
)

PER = 1000.0                     # sonuçlar 1.000 $ anapara başına
LOW_GROUP_MAX_RATE = 0.07        # Düşük grubun batık oranı bu değerin altında kalmalı
GRID_STEP = 1e-4                 # eşik ızgarası = model kartına yazılan hassasiyet (4 ondalık)
H5_RATIO = 3.0
NEAR_OPT_TOL = 1.0               # bilgi için: net kârı en yüksekten en çok 1 $ (1.000 $ başına) düşük eşikler
SANITY_TOL = 1e-6
GROUPS = ["Düşük", "Orta", "Yüksek"]
MONETARY_DIR = PROJECT_ROOT / "data" / "benchmark"
CALIBRATION_METRICS = REPORTS / "calibration_metrics.json"
OUT_JSON = REPORTS / "profit_metrics.json"
C_MODEL, C_GRADE = "#1baf7a", "#eb6834"     # T4.1 şekillerindeki LightGBM yeşili; kategorik 2. yuva turuncu
MD_START, MD_END = "<!-- T5.3 başlangıç -->", "<!-- T5.3 bitiş -->"


# ---------------------------------------------------------------------------
# Parasal bileşenler
# ---------------------------------------------------------------------------
def realized_loss(amount, rec_prncp, recoveries, fee) -> np.ndarray:
    """Kredi başına anapara kaybı: anapara − geri alınan anapara − batık sonrası tahsilat + tahsilat masrafı.
    Temerrütten önce ödenen faiz bu kaybı azaltmaz."""
    return (np.asarray(amount, float) - np.asarray(rec_prncp, float) - np.asarray(recoveries, float)
            + np.asarray(fee, float))


def estimate_lgd(y, amount, rec_prncp, recoveries, fee) -> float:
    """Batık kredilerde anaparayla ağırlıklı gerçekleşen kayıp oranı."""
    y = np.asarray(y).astype(int)
    bad = y == 1
    if not bad.any():
        raise ValueError("Batık kredi yok; kayıp oranı ölçülemez")
    amount = np.asarray(amount, float)
    return float(realized_loss(amount, rec_prncp, recoveries, fee)[bad].sum() / amount[bad].sum())


def lgd_from_frame(df: pd.DataFrame, target: str) -> float:
    return estimate_lgd(df[target], df["funded_amnt"], df["total_rec_prncp"], df["recoveries"],
                        df["collection_recovery_fee"])


def good_income(amount, total_pymnt) -> np.ndarray:
    """Sağlam kredinin gerçekleşen geliri (faiz + ücretler): toplam ödeme − anapara."""
    return np.asarray(total_pymnt, float) - np.asarray(amount, float)


def contributions(y, income, amount, lgd: float) -> np.ndarray:
    """Kabul edildiğinde kredinin kâra katkısı: sağlamsa gelir, batıksa −LGD × anapara."""
    y = np.asarray(y).astype(int)
    return np.where(y == 0, np.asarray(income, float), -lgd * np.asarray(amount, float))


# ---------------------------------------------------------------------------
# Eğri ve eşikler
# ---------------------------------------------------------------------------
def net_profit(y, p, income, amount, lgd: float, t: float) -> float:
    """p < t kabul edilir; 1.000 $ başına net kâr (payda: kümedeki tüm anapara)."""
    accept = np.asarray(p, float) < t
    c = contributions(y, income, amount, lgd)
    return float(PER * c[accept].sum() / np.asarray(amount, float).sum())


def threshold_grid(p, step: float = GRID_STEP) -> np.ndarray:
    """Skorların kapsadığı aralıkta 4 ondalıklı eşikler + 1,0 (hiç red yok)."""
    p = np.asarray(p, float)
    lo = np.floor(p.min() / step) * step
    hi = np.ceil(p.max() / step) * step + step
    grid = np.round(np.arange(lo, hi + step / 2, step), 4)
    return np.unique(np.append(grid[(grid > 0) & (grid <= 1)], 1.0))


def profit_curve(y, p, income, amount, lgd: float, thresholds,
                 realized=None) -> pd.DataFrame:
    """Her eşik için red oranı, kabul edilenlerin batık oranı ve net kâr (kümülatif toplamlarla, vektörel).

    `realized` verilirse batık kredilerde varsayım yerine kredi başına gerçekleşen kayıpla hesaplanan net kâr da
    yazılır (yalnızca bilgi; seçim varsayımla yapılır).
    """
    y = np.asarray(y).astype(int)
    p = np.asarray(p, float)
    amount = np.asarray(amount, float)
    order = np.argsort(p, kind="mergesort")
    ps = p[order]
    total = amount.sum()
    cum = lambda v: np.concatenate([[0.0], np.cumsum(np.asarray(v, float)[order])])
    c_cum = cum(contributions(y, income, amount, lgd))
    y_cum = cum(y)
    a_cum = cum(amount)
    t = np.asarray(thresholds, float)
    k = np.searchsorted(ps, t, side="left")          # p < t olan kayıt sayısı
    n = len(p)
    with np.errstate(invalid="ignore", divide="ignore"):
        acc_rate = np.where(k > 0, y_cum[k] / np.maximum(k, 1), np.nan)
        rej_rate = np.where(k < n, (y_cum[-1] - y_cum[k]) / np.maximum(n - k, 1), np.nan)
    out = pd.DataFrame({
        "threshold": t, "n_accept": k, "reject_rate": 1 - k / n,
        "accepted_default_rate": acc_rate, "rejected_default_rate": rej_rate,
        "principal_reject_share": 1 - a_cum[k] / total,
        "net_profit": PER * c_cum[k] / total,
    })
    if realized is not None:
        r_contrib = np.where(y == 0, np.asarray(income, float), -np.asarray(realized, float))
        out["net_profit_realized"] = PER * cum(r_contrib)[k] / total
    return out


def select_high(curve: pd.DataFrame) -> float:
    """Net kârı en yüksek eşik; eşitlikte büyük eşik (daha az red)."""
    best = curve["net_profit"].max()
    return float(curve.loc[np.isclose(curve["net_profit"], best, rtol=0, atol=1e-9), "threshold"].max())


def select_low(y, p, t_high: float, thresholds, max_rate: float = LOW_GROUP_MAX_RATE) -> float | None:
    """t ≤ yüksek eşiği koşuluyla {p < t} grubunun batık oranı < max_rate olan en büyük t; yoksa None."""
    y = np.asarray(y).astype(int)
    p = np.asarray(p, float)
    order = np.argsort(p, kind="mergesort")
    ps, y_cum = p[order], np.concatenate([[0], np.cumsum(y[order])])
    t = np.asarray(thresholds, float)
    t = t[t <= t_high]
    k = np.searchsorted(ps, t, side="left")
    ok = (k > 0) & (y_cum[k] < max_rate * np.maximum(k, 1))
    return float(t[ok].max()) if ok.any() else None


def assign_groups(p, low: float, high: float) -> np.ndarray:
    """Arka uçtaki risk_group ile aynı kural."""
    p = np.asarray(p, float)
    return np.where(p < low, GROUPS[0], np.where(p < high, GROUPS[1], GROUPS[2]))


def group_table(y, p, amount, low: float, high: float) -> pd.DataFrame:
    g = assign_groups(p, low, high)
    df = pd.DataFrame({"group": g, "y": np.asarray(y).astype(int), "p": np.asarray(p, float),
                       "a": np.asarray(amount, float)})
    tab = (df.groupby("group").agg(n=("y", "size"), observed_default_rate=("y", "mean"),
                                   mean_pred=("p", "mean"), principal=("a", "sum"))
           .reindex(GROUPS))
    tab["n"] = tab["n"].fillna(0).astype(int)
    tab["share"] = tab["n"] / len(df)
    tab["principal_share"] = tab["principal"] / df["a"].sum()
    return tab.drop(columns="principal").reset_index()[
        ["group", "n", "share", "observed_default_rate", "mean_pred", "principal_share"]]


def h5_check(tab: pd.DataFrame, ratio: float = H5_RATIO) -> dict:
    rate = tab.set_index("group")["observed_default_rate"]
    lo, hi = float(rate["Düşük"]), float(rate["Yüksek"])
    r = hi / lo if lo > 0 else float("inf")
    return {"high_rate": hi, "low_rate": lo, "ratio": r, "required": ratio, "passed": bool(r >= ratio)}


# ---------------------------------------------------------------------------
# Kurum notu, aynı red oranında
# ---------------------------------------------------------------------------
def grade_reject_weights(grade, reject_rate: float) -> np.ndarray:
    """Her kredinin reddedilme ağırlığı (0–1): G'den A'ya tam sınıflar, sınır sınıfta orantılı pay."""
    g = pd.Series(grade).astype(str).str.strip().str.upper().to_numpy()
    if not 0 <= reject_rate <= 1:
        raise ValueError("Red oranı 0 ile 1 arasında olmalı")
    unknown = sorted(set(g) - set(GRADE_ORDER))
    if unknown:
        raise ValueError(f"Beklenmeyen not değer(ler)i: {unknown}")
    w = np.zeros(len(g))
    remaining = reject_rate * len(g)
    for cls in reversed(GRADE_ORDER):
        m = g == cls
        c = m.sum()
        if c == 0 or remaining <= 0:
            continue
        take = min(1.0, remaining / c)
        w[m] = take
        remaining -= take * c
    return w


def weighted_outcome(y, income, amount, lgd: float, reject_w, realized=None) -> dict:
    """Ağırlıklı kabul (1 − w) ile net kâr ve batık oranları."""
    y = np.asarray(y).astype(int)
    amount = np.asarray(amount, float)
    acc = 1 - np.asarray(reject_w, float)
    rej = 1 - acc
    c = contributions(y, income, amount, lgd)
    out = {
        "reject_rate": float(rej.mean()),
        "net_profit": float(PER * (acc * c).sum() / amount.sum()),
        "accepted_default_rate": float((acc * y).sum() / acc.sum()) if acc.sum() else float("nan"),
        "rejected_default_rate": float((rej * y).sum() / rej.sum()) if rej.sum() else float("nan"),
    }
    if realized is not None:
        rc = np.where(y == 0, np.asarray(income, float), -np.asarray(realized, float))
        out["net_profit_realized"] = float(PER * (acc * rc).sum() / amount.sum())
    return out


def model_reject_weights(p, t_high: float) -> np.ndarray:
    return (np.asarray(p, float) >= t_high).astype(float)


def grade_cut_points(grade) -> list[tuple[str, float]]:
    """Doğal not kesimleri: hiç red yok, G, F–G, E–G, ... (red oranlarıyla)."""
    g = pd.Series(grade).astype(str).str.strip().str.upper()
    share = g.value_counts(normalize=True)
    cuts, cum = [("red yok", 0.0)], 0.0
    worst = GRADE_ORDER[-1]
    for cls in reversed(GRADE_ORDER[1:]):      # A'nın da reddi = %100 red; gösterilmez
        cum += float(share.get(cls, 0.0))
        cuts.append((cls if cls == worst else f"{cls}–{worst}", cum))
    return cuts


# ---------------------------------------------------------------------------
# Veri
# ---------------------------------------------------------------------------
def load_monetary(split: str) -> pd.DataFrame:
    if split not in ("train", "valid"):
        raise ValueError("Yalnızca train/valid parasal dosyaları okunur; test kilitlidir")
    path = MONETARY_DIR / f"monetary_{split}.parquet"
    if not path.exists():
        raise FileNotFoundError(f"{path} yok; önce `python -m src.data.eval_columns` çalıştırın.")
    return pd.read_parquet(path)


def attach(frame: pd.DataFrame, other: pd.DataFrame, what: str) -> pd.DataFrame:
    """id ile birleştirir; her kaydın eşleşmesi zorunludur."""
    out = frame.merge(other, on=ID_COL, how="left", validate="one_to_one")
    miss = int(out[other.columns.drop(ID_COL)].isna().any(axis=1).sum())
    if miss:
        raise ValueError(f"{miss} kayıt için {what} bulunamadı")
    return out


def load_model(card_path: Path):
    card = json.loads(card_path.read_text(encoding="utf-8"))
    path = PROJECT_ROOT / card["model_file"]
    sha = file_sha256(path)
    if sha != card["model_sha256"]:
        raise RuntimeError(f"{path.name} SHA-256 model kartıyla uyuşmuyor; kalibrasyonu yeniden çalıştırın.")
    model = joblib.load(path)
    cols = model_input_columns(model)
    assert_no_leakage(cols)
    clash = [c for c in MONETARY_COLS if c in cols]
    if clash:
        raise RuntimeError(f"Parasal sütun model girdisinde: {clash}")
    return model, card, sha


def calibration_sanity(card: dict, auc_b: float) -> dict:
    if not CALIBRATION_METRICS.exists():
        return {"checked": False, "reason": "calibration_metrics.json yok"}
    rec = json.loads(CALIBRATION_METRICS.read_text(encoding="utf-8"))
    method = card.get("calibration", {}).get("method")
    ref = rec.get("metrics", {}).get("valid_B", {}).get(method, {}).get("roc_auc")
    if ref is None or rec.get("model_sha256") != card.get("model_sha256"):
        return {"checked": False, "reason": "calibration_metrics.json bu model dosyasına ait değil"}
    if abs(ref - auc_b) > SANITY_TOL:
        raise RuntimeError(f"B ROC-AUC {auc_b:.6f}, calibration_metrics.json kaydı {ref:.6f} ile uyuşmuyor")
    return {"checked": True, "recorded_valid_B_roc_auc": ref, "recomputed": auc_b, "tolerance": SANITY_TOL}


# ---------------------------------------------------------------------------
# Şekiller
# ---------------------------------------------------------------------------
def _pct(v: float, nd: int = 1) -> str:
    return "%" + tr_num(100 * v, nd)


def _int(v: int) -> str:
    return f"{int(v):,}".replace(",", ".")


def plot_profit(curve: pd.DataFrame, grade_curve: pd.DataFrame, sel: dict, path: Path) -> None:
    fig, (ax1, ax2) = plt.subplots(1, 2, figsize=(12, 4.6))
    c = curve[curve["threshold"] < 1.0]
    upper = float(c.loc[c["reject_rate"] > 0.001, "threshold"].max()) if (c["reject_rate"] > 0.001).any() else 1.0
    c = c[c["threshold"] <= upper]

    ax1.plot(c["threshold"], c["net_profit"], color=C_MODEL, lw=2)
    for key, label, ls in (("high", "Yüksek eşiği", "-"), ("low", "Düşük eşiği", "--")):
        t = sel.get(key)
        if t is None:
            continue
        ax1.axvline(t, color=INK2, lw=1, ls=ls)
        ax1.annotate(f"{label} {tr_num(t, 4)}", (t, ax1.get_ylim()[0]), xytext=(4, 6),
                     textcoords="offset points", color=INK2, fontsize=9, rotation=90, va="bottom")
    ax1.scatter([sel["high"]], [sel["net_profit_high"]], s=40, color=C_MODEL, zorder=3,
                edgecolor="white", linewidth=1.5)
    ax1.set_title("Net kâr — eşiğe göre (doğrulama B)")
    ax1.set_xlabel("Yüksek eşiği (p ≥ eşik → red)")
    ax1.set_ylabel("Net kâr (\\$ / 1.000 \\$ anapara)")
    ax1.xaxis.set_major_formatter(TR_AXIS)
    ax1.yaxis.set_major_formatter(TR_AXIS)

    m = curve.sort_values("reject_rate")
    m = m[m["reject_rate"] <= 0.6]
    ax2.plot(100 * m["reject_rate"], m["net_profit"], color=C_MODEL, lw=2)
    gc = grade_curve[grade_curve["reject_rate"] <= 0.6]
    ax2.plot(100 * gc["reject_rate"], gc["net_profit"], color=C_GRADE, lw=2, marker="o", ms=8,
             markeredgecolor="white", markeredgewidth=1.5)
    prev_x = -np.inf
    for _, r in gc.iterrows():
        if r["label"] == "red yok":
            continue
        x = 100 * r["reject_rate"]
        # yakın kesimlerde (ör. G ve F–G) etiketler üst üste binmesin: ikincisi sağa kaydırılır
        close = x - prev_x < 3
        ax2.annotate(r["label"], (x, r["net_profit"]), xytext=(6 if close else 0, -14),
                     textcoords="offset points", ha="left" if close else "center", color=INK2, fontsize=8)
        prev_x = x
    ax2.axvline(100 * sel["reject_rate"], color=MUTED, lw=1)
    ax2.annotate(f"seçilen red oranı {_pct(sel['reject_rate'])}", (100 * sel["reject_rate"], ax2.get_ylim()[1]),
                 xytext=(4, -12), textcoords="offset points", color=INK2, fontsize=9)
    # Doğrudan etiketler (renk tek başına kimlik taşımasın)
    last_m = m.iloc[-1]
    ax2.annotate("Model", (100 * last_m["reject_rate"], last_m["net_profit"]), xytext=(4, 0),
                 textcoords="offset points", color=INK2, fontsize=9, va="center")
    last_g = gc.iloc[-1]
    ax2.annotate("Kurum notu", (100 * last_g["reject_rate"], last_g["net_profit"]), xytext=(-10, 0),
                 textcoords="offset points", color=INK2, fontsize=9, va="center", ha="right")
    ax2.set_title("Net kâr — red oranına göre: model ve kurum notu")
    ax2.set_xlabel("Red oranı (%)")
    ax2.set_ylabel("Net kâr (\\$ / 1.000 \\$ anapara)")
    ax2.xaxis.set_major_formatter(TR_AXIS)
    ax2.yaxis.set_major_formatter(TR_AXIS)
    ax2.legend(handles=[plt.Line2D([], [], color=C_MODEL, lw=2, label="Model (lgbm_bureau20_platt)"),
                        plt.Line2D([], [], color=C_GRADE, lw=2, marker="o", label="Kurum notu (A–G)")],
               loc="lower left")
    fig.tight_layout()
    fig.savefig(path, dpi=150)
    plt.close(fig)


def plot_groups(tab: pd.DataFrame, path: Path) -> None:
    fig, (ax1, ax2) = plt.subplots(1, 2, figsize=(10, 4))
    x = np.arange(len(tab))
    ax1.bar(x, 100 * tab["share"], color=C_MODEL, width=0.6)
    for i, v in enumerate(tab["share"]):
        ax1.annotate(_pct(v), (i, 100 * v), xytext=(0, 3), textcoords="offset points", ha="center",
                     color=INK2, fontsize=9)
    ax1.set_xticks(x, tab["group"])
    ax1.set_title("Grup payı (doğrulama B)")
    ax1.set_ylabel("Kredi payı (%)")
    ax1.yaxis.set_major_formatter(TR_AXIS)

    ax2.bar(x, 100 * tab["observed_default_rate"], color=C_MODEL, width=0.6, label="Gözlenen batık oranı")
    ax2.scatter(x, 100 * tab["mean_pred"], color=INK2, marker="D", s=40, zorder=3, edgecolor="white",
                linewidth=1.5, label="Ortalama kalibre olasılık")
    for i, v in enumerate(tab["observed_default_rate"]):
        ax2.annotate(_pct(v), (i, 100 * v), xytext=(12, 3), textcoords="offset points", ha="left",
                     color=INK2, fontsize=9)
    ax2.set_xticks(x, tab["group"])
    ax2.set_title("Gruplarda batık oranı (doğrulama B)")
    ax2.set_ylabel("Batık oranı (%)")
    ax2.yaxis.set_major_formatter(TR_AXIS)
    ax2.legend(loc="upper left")
    fig.tight_layout()
    fig.savefig(path, dpi=150)
    plt.close(fig)


# ---------------------------------------------------------------------------
# Model kartı
# ---------------------------------------------------------------------------
def update_card_json(card_path: Path, rep: dict) -> None:
    card = json.loads(card_path.read_text(encoding="utf-8"))
    card.pop("thresholds_status", None)
    th = rep["thresholds"]
    card["thresholds"] = {"low": th["low"], "high": th["high"]}
    card["thresholds_info"] = {
        "selected_on": "valid_B (Temmuz–Aralık 2014)",
        "high_rule": "doğrulama B'de net kârı en yüksek yapan eşik (p ≥ high → Yüksek)",
        "low_rule": f"Düşük grubun (p < low) B'deki batık oranı < {LOW_GROUP_MAX_RATE} olan en büyük eşik",
        "lgd_assumption": rep["lgd"]["assumption"], "lgd_source": "train (2007–2013)",
        "lgd_definition": "anapara kaybı (funded − total_rec_prncp − recoveries + collection_recovery_fee) / funded",
        "profit_metrics_file": "reports/profit_metrics.json",
        "git_commit": rep["git_commit"], "generated_on": rep["generated_on"],
    }
    card_path.write_text(json.dumps(card, indent=2, ensure_ascii=False), encoding="utf-8")


def render_md_section(rep: dict) -> str:
    th, lgd, gB = rep["thresholds"], rep["lgd"], rep["groups"]["valid_B"]
    h5, cmp_ = rep["h5_valid_B"], rep["grade_same_reject_valid_B"]
    rows = "\n".join(
        f"| {g['group']} | {_int(g['n'])} | {_pct(g['share'])} | {_pct(g['observed_default_rate'], 2)} | "
        f"{tr_num(g['mean_pred'], 4)} | {_pct(g['principal_share'])} |"
        for g in gB)
    mo, gr = cmp_["model"], cmp_["grade"]
    low_txt = tr_num(th["low"], 4) if th["low"] is not None else "bulunamadı"
    return f"""{MD_START}
## 8. Risk eşikleri ve net kâr (T5.3)
> Bu bölüm `python -m src.evaluation.profit` tarafından eklenir (kaynak: `reports/profit_metrics.json`).
> Kalibrasyon yeniden çalıştırılırsa bu betik de yeniden çalıştırılmalıdır. Son üretim: {rep['generated_on']}.

| Eşik | Değer | Kural (doğrulama B, Tem–Ara 2014) |
|---|---|---|
| Düşük | {low_txt} | Düşük grubun (p < eşik) batık oranı %{tr_num(100 * LOW_GROUP_MAX_RATE, 0)}'nin altında kalan en büyük değer |
| Yüksek | {tr_num(th['high'], 4)} | Net kârı en yüksek yapan değer (p ≥ eşik → Yüksek, red) |

Net kâr: kabul edilen sağlam kredilerin gerçekleşen geliri (toplam ödeme − anapara) − kabul edilen batık
kredilerin kaybı (kayıp oranı × anapara), 1.000 $ anapara başına. Kayıp oranı, eğitimdeki batık kredilerde
gerçekleşen anapara kaybıdır (geri alınmayan anapara − tahsilat + masraf; batık kredilerin ödediği faiz gelir
sayılmaz): {tr_num(lgd['assumption'], 4)} (doğrulama B'de gerçekleşen: {tr_num(lgd['valid_B'], 4)}).
Seçilen eşikte B'de net kâr {tr_num(rep['selection']['net_profit_high'], 2)} $ (hiç red yapılmazsa
{tr_num(rep['selection']['net_profit_no_reject'], 2)} $); red oranı {_pct(rep['selection']['reject_rate'])}.

| Grup | Kredi | Pay | Gözlenen batık oranı | Ort. kalibre olasılık | Anapara payı |
|---|---|---|---|---|---|
{rows}

- H5 provası (B): Yüksek / Düşük batık oranı = {tr_num(h5['ratio'], 2)} (gerekli ≥ {tr_num(h5['required'], 0)}) →
  {'sağlandı' if h5['passed'] else 'sağlanmadı'}. Asıl sınama test kümesinde (T8.1).
- Kurum notu, aynı red oranında ({_pct(cmp_['reject_rate'])}): net kâr model {tr_num(mo['net_profit'], 2)} $,
  not {tr_num(gr['net_profit'], 2)} $; kabul edilenlerde batık oranı model {_pct(mo['accepted_default_rate'], 2)},
  not {_pct(gr['accepted_default_rate'], 2)}. Nokta tahminidir; güven aralıkları T6.1'de.
- Şekiller: `reports/figures/profit_curve.png`, `reports/figures/risk_groups.png`.
{MD_END}
"""


def update_card_md(md_path: Path, rep: dict) -> None:
    text = md_path.read_text(encoding="utf-8")
    th = rep["thresholds"]
    low_txt = tr_num(th["low"], 4) if th["low"] is not None else "bulunamadı"
    text = re.sub(r"^\| Risk eşikleri \|.*$",
                  f"| Risk eşikleri | Düşük < {low_txt} ≤ Orta < {tr_num(th['high'], 4)} ≤ Yüksek (T5.3, Bölüm 8) |",
                  text, count=1, flags=re.M)
    text = text.replace("- Eşikler bu sürümde yoktur; arka uç model kartında eşik bulamazsa geçici eşiklerle çalışır.",
                        "- Eşikler T5.3'te doğrulama B'de seçildi (Bölüm 8); `model_card.json` içindeki "
                        "`thresholds` anahtarından okunur.")
    section = render_md_section(rep)
    if MD_START in text and MD_END in text:
        text = re.sub(re.escape(MD_START) + r".*?" + re.escape(MD_END) + r"\n?", lambda _: section, text,
                      flags=re.S)
    else:
        text = text.rstrip("\n") + "\n\n" + section
    md_path.write_text(text, encoding="utf-8")


# ---------------------------------------------------------------------------
# Ana akış
# ---------------------------------------------------------------------------
def main(card_path: Path, write_card: bool) -> None:
    for d in (FIG_DIR, TAB_DIR):
        d.mkdir(parents=True, exist_ok=True)

    model, card, sha = load_model(card_path)

    # Kayıp oranı varsayımı: yalnızca eğitim kümesinin hedefi ve parasal dosyası
    X_tr, y_tr = load_split("train")
    tr = pd.DataFrame({ID_COL: X_tr[ID_COL].astype(str).to_numpy(), "target": y_tr.to_numpy()})
    del X_tr
    mon_tr = load_monetary("train")
    tr = attach(tr, mon_tr.assign(**{ID_COL: mon_tr[ID_COL].astype(str)}), "parasal tutar (train)")
    lgd = lgd_from_frame(tr, "target")

    # Doğrulama: önce tahmin (yalnızca model sütunları), sonra id ile parasal tutar ve not
    X_va, y_va = load_split("valid")
    X_a, y_a, X_b, y_b = split_valid_ab(X_va, y_va)
    mon = load_monetary("valid")
    bench = load_grade_benchmark("valid")[[ID_COL, BENCHMARK_COL]]
    parts = {}
    for name, X, y in (("valid_A", X_a, y_a), ("valid_B", X_b, y_b)):
        p = model.predict_proba(X)[:, 1]
        df = pd.DataFrame({ID_COL: X[ID_COL].astype(str).to_numpy(), "y": y.to_numpy().astype(int), "p": p})
        df = attach(df, mon.assign(**{ID_COL: mon[ID_COL].astype(str)}), "parasal tutar")
        df = attach(df, bench.assign(**{ID_COL: bench[ID_COL].astype(str)}), "kurum notu")
        df["income"] = good_income(df["funded_amnt"], df["total_pymnt"])
        df["loss_realized"] = realized_loss(df["funded_amnt"], df["total_rec_prncp"], df["recoveries"],
                                            df["collection_recovery_fee"])
        parts[name] = df

    B = parts["valid_B"]
    sanity = calibration_sanity(card, evaluate(B["y"], B["p"])["roc_auc"])
    lgd_b = lgd_from_frame(B, "y")

    # --- Eğri ve eşikler (B) ------------------------------------------------------
    grid = threshold_grid(B["p"])
    curve = profit_curve(B["y"], B["p"], B["income"], B["funded_amnt"], lgd, grid, realized=B["loss_realized"])
    t_high = select_high(curve)
    t_low = select_low(B["y"], B["p"], t_high, grid)
    row_high = curve.loc[curve["threshold"] == t_high].iloc[0]
    near = curve.loc[curve["net_profit"] >= row_high["net_profit"] - NEAR_OPT_TOL, "threshold"]
    no_rej = curve.loc[curve["threshold"] == 1.0].iloc[0]
    curve.to_csv(TAB_DIR / "profit_curve_B.csv", index=False, encoding="utf-8")

    # --- Gruplar ve H5 ---------------------------------------------------------------
    low_for_groups = t_low if t_low is not None else 0.0
    groups = {k: group_table(v["y"], v["p"], v["funded_amnt"], low_for_groups, t_high) for k, v in parts.items()}
    pd.concat([g.assign(set=k) for k, g in groups.items()], ignore_index=True).to_csv(
        TAB_DIR / "risk_groups.csv", index=False, encoding="utf-8")
    h5 = h5_check(groups["valid_B"]) if t_low is not None else {"passed": None, "reason": "Düşük eşiği bulunamadı"}

    # --- Kurum notu, aynı red oranında (B) -----------------------------------------
    r = float((B["p"] >= t_high).mean())
    args = (B["y"], B["income"], B["funded_amnt"], lgd)
    mo = weighted_outcome(*args, model_reject_weights(B["p"], t_high), realized=B["loss_realized"])
    gr = weighted_outcome(*args, grade_reject_weights(B[BENCHMARK_COL], r), realized=B["loss_realized"])
    cmp_rows = [{"rule": "selected_threshold", "scorer": "model", **mo},
                {"rule": "selected_threshold", "scorer": "grade", **gr}]
    grade_curve = []
    for label, rr in grade_cut_points(B[BENCHMARK_COL]):
        g_out = weighted_outcome(*args, grade_reject_weights(B[BENCHMARK_COL], rr))
        # modeli aynı red oranında: en yüksek p'li ⌈rr·n⌉ kredi reddedilir
        n_rej = int(round(rr * len(B)))
        w = np.zeros(len(B))
        if n_rej:
            w[np.argsort(-B["p"].to_numpy(), kind="mergesort")[:n_rej]] = 1.0
        m_out = weighted_outcome(*args, w)
        grade_curve.append({"label": label, **g_out})
        if label != "red yok":
            cmp_rows += [{"rule": f"grade_cut_{label}", "scorer": "model", **m_out},
                         {"rule": f"grade_cut_{label}", "scorer": "grade", **g_out}]
    grade_curve = pd.DataFrame(grade_curve)
    pd.DataFrame(cmp_rows).to_csv(TAB_DIR / "grade_same_reject.csv", index=False, encoding="utf-8")

    sel = {"high": t_high, "low": t_low, "net_profit_high": float(row_high["net_profit"]),
           "net_profit_no_reject": float(no_rej["net_profit"]), "reject_rate": float(row_high["reject_rate"])}
    plot_profit(curve, grade_curve, sel, FIG_DIR / "profit_curve.png")
    plot_groups(groups["valid_B"], FIG_DIR / "risk_groups.png")

    def recs(df: pd.DataFrame) -> list[dict]:
        return json.loads(df.to_json(orient="records", force_ascii=False))

    rep = {
        "task": "T5.3 Net kâr eğrisi ve eşikler (Tunahan'ın kısmı)",
        "git_commit": git_commit(),
        "generated_on": date.today().isoformat(),
        "model": {"version": card["model_version"], "file": card["model_file"], "sha256": sha},
        "calibration_sanity_check": sanity,
        "data": {"n_train": int(len(tr)), "n_valid_A": int(len(parts["valid_A"])),
                 "n_valid_B": int(len(B)), "monetary_files": ["data/benchmark/monetary_train.parquet",
                                                                 "data/benchmark/monetary_valid.parquet"],
                 "test_set_opened": False},
        "profit_definition": {
            "unit": "$ / 1.000 $ anapara (payda: kümedeki tüm kredilerin funded_amnt toplamı)",
            "good_income": "total_pymnt − funded_amnt (gerçekleşen)",
            "bad_loss": "LGD × funded_amnt",
            "lgd": "Σ[funded_amnt − total_rec_prncp − recoveries + collection_recovery_fee] / Σ funded_amnt, "
                   "batık krediler (anapara kaybı; batık kredinin ödediği faiz gelir sayılmaz)",
            "accept_rule": "p < high",
        },
        "lgd": {"assumption": lgd, "source": "train", "valid_B": lgd_b},
        "setup": {"selection_set": "valid_B", "grid_step": GRID_STEP, "low_group_max_rate": LOW_GROUP_MAX_RATE,
                  "high_rule": "max net kâr (eşitlikte büyük eşik)",
                  "low_rule": "t ≤ high ve batık oranı(p < t) < low_group_max_rate olan en büyük t",
                  "group_rule": "p < low → Düşük; low ≤ p < high → Orta; p ≥ high → Yüksek"},
        "thresholds": {"low": t_low, "high": t_high},
        "selection": {
            **{k: v for k, v in sel.items() if k not in ("high", "low")},
            "net_profit_realized_high": float(row_high["net_profit_realized"]),
            "accepted_default_rate": float(row_high["accepted_default_rate"]),
            "near_optimal_threshold_range": [float(near.min()), float(near.max())],
            "near_optimal_tolerance": NEAR_OPT_TOL,
        },
        "groups": {k: recs(v) for k, v in groups.items()},
        "h5_valid_B": h5,
        "grade_same_reject_valid_B": {"reject_rate": r, "model": mo, "grade": gr,
                                      "diff_net_profit_model_minus_grade": mo["net_profit"] - gr["net_profit"],
                                      "method": "not: G'den A'ya tam sınıf + sınır sınıfta orantılı pay",
                                      "note": "Nokta tahmini; eşli yeniden örnekleme ve DeLong T6.1'de."},
        "grade_cut_points_valid_B": recs(grade_curve),
        "outputs": {"curve": "reports/tables/profit_curve_B.csv", "groups": "reports/tables/risk_groups.csv",
                    "grade": "reports/tables/grade_same_reject.csv",
                    "figures": ["reports/figures/profit_curve.png", "reports/figures/risk_groups.png"],
                    "model_card": "docs/model_karti.md", "model_card_json": "models/artifacts/model_card.json"},
    }
    OUT_JSON.write_text(json.dumps(rep, indent=2, ensure_ascii=False), encoding="utf-8")
    if write_card and t_low is not None:
        update_card_json(card_path, rep)
        update_card_md(MODEL_CARD_MD, rep)
    elif write_card:
        print("UYARI: Düşük eşiği bulunamadı; model kartı güncellenmedi.")

    print(f"LGD varsayımı (train): {lgd:.4f}   B'de gerçekleşen: {lgd_b:.4f}")
    print(f"Eşikler (B): düşük={t_low}  yüksek={t_high}  red oranı={sel['reject_rate']:.4f}")
    print(f"Net kâr (B, 1.000 $ başına): seçilen {sel['net_profit_high']:.2f}  red yok {sel['net_profit_no_reject']:.2f}"
          f"  (en iyiye 1 $ yakın eşik aralığı {near.min():.4f}–{near.max():.4f})")
    print(groups["valid_B"].round(4).to_string(index=False))
    print(f"H5 (B): {h5}")
    print(f"Aynı red oranında net kâr: model {mo['net_profit']:.2f}  kurum notu {gr['net_profit']:.2f}")
    print(f"Yazıldı: {OUT_JSON.relative_to(PROJECT_ROOT)}")


if __name__ == "__main__":
    ap = argparse.ArgumentParser(description="KrediLens T5.3 net kâr eğrisi ve eşikler")
    ap.add_argument("--card", type=Path, default=MODEL_CARD_JSON, help="model_card.json yolu")
    ap.add_argument("--no-card", action="store_true", help="Model kartını güncelleme (yalnızca raporlar)")
    a = ap.parse_args()
    main(a.card, not a.no_card)
