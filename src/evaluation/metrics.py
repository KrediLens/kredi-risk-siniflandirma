"""KrediLens — ortak değerlendirme fonksiyonları (T3.2; T4.x, T6.1 ve T7.x'te de kullanılır).

Kurallar:
  - Skor yönü: yüksek skor = yüksek batık riski (y = 1: Charged Off).
  - Yeniden örneklemede random_state=42; aralıklar yüzdelik (percentile) bootstrap ile.
  - Model ile kurum notu karşılaştırmasında aynı yeniden örneklemler kullanılır (paired_bootstrap_diff).
"""
from __future__ import annotations

from typing import Callable, Mapping

import numpy as np
import pandas as pd
from sklearn.metrics import brier_score_loss, log_loss as sk_log_loss, roc_auc_score, roc_curve

MetricFn = Callable[[np.ndarray, np.ndarray], float]


def _check(y, p) -> tuple[np.ndarray, np.ndarray]:
    y = np.asarray(y).ravel()
    p = np.asarray(p, dtype=float).ravel()
    if y.shape != p.shape:
        raise ValueError(f"y ve p uzunlukları farklı: {y.shape} != {p.shape}")
    if not np.isin(y, [0, 1]).all():
        raise ValueError("y yalnızca 0/1 içermeli")
    if np.isnan(p).any():
        raise ValueError("Skorlarda eksik değer var")
    return y.astype(int), p


# ---------------------------------------------------------------------------
# Ayırt etme gücü
# ---------------------------------------------------------------------------
def roc_auc(y, p) -> float:
    y, p = _check(y, p)
    return float(roc_auc_score(y, p))


def gini(y, p) -> float:
    return 2 * roc_auc(y, p) - 1


def _ks_parts(y, p):
    y, p = _check(y, p)
    fpr, tpr, thr = roc_curve(y, p)
    diff = np.abs(tpr - fpr)
    i = int(np.argmax(diff))
    return float(diff[i]), float(thr[i])


def ks_statistic(y, p) -> float:
    """Batık ve ödenen kredilerin kümülatif skor dağılımları arasındaki en büyük fark."""
    return _ks_parts(y, p)[0]


def ks_threshold(y, p) -> float:
    """KS farkının en büyük olduğu skor eşiği."""
    return _ks_parts(y, p)[1]


# ---------------------------------------------------------------------------
# Olasılık kalitesi
# ---------------------------------------------------------------------------
def brier(y, p) -> float:
    y, p = _check(y, p)
    return float(brier_score_loss(y, p))


def log_loss(y, p) -> float:
    y, p = _check(y, p)
    return float(sk_log_loss(y, np.clip(p, 1e-15, 1 - 1e-15), labels=[0, 1]))


def _bin_edges(p: np.ndarray, n_bins: int, strategy: str) -> np.ndarray:
    if strategy == "uniform":
        return np.linspace(0.0, 1.0, n_bins + 1)
    if strategy == "quantile":
        edges = np.unique(np.quantile(p, np.linspace(0, 1, n_bins + 1)))
        edges[0], edges[-1] = 0.0, 1.0
        return edges
    raise ValueError("strategy 'uniform' ya da 'quantile' olmalı")


def reliability_table(y, p, n_bins: int = 10, strategy: str = "uniform") -> pd.DataFrame:
    """Kutu başına ortalama tahmin, gözlenen oran ve kayıt sayısı (güvenilirlik eğrisi için)."""
    y, p = _check(y, p)
    edges = _bin_edges(p, n_bins, strategy)
    idx = np.clip(np.digitize(p, edges[1:-1], right=True), 0, len(edges) - 2)
    df = pd.DataFrame({"bin": idx, "y": y, "p": p})
    g = df.groupby("bin").agg(n=("y", "size"), observed=("y", "mean"), mean_pred=("p", "mean")).reset_index()
    g["bin_low"] = edges[g["bin"]]
    g["bin_high"] = edges[g["bin"] + 1]
    return g[["bin", "bin_low", "bin_high", "n", "mean_pred", "observed"]]


def ece(y, p, n_bins: int = 10, strategy: str = "uniform") -> float:
    """Beklenen kalibrasyon hatası: kutu payıyla ağırlıklı |gözlenen − ortalama tahmin|."""
    t = reliability_table(y, p, n_bins, strategy)
    return float((t["n"] / t["n"].sum() * (t["observed"] - t["mean_pred"]).abs()).sum())


# ---------------------------------------------------------------------------
# Toplu değerlendirme
# ---------------------------------------------------------------------------
def evaluate(y, p, ece_bins: int = 10) -> dict:
    y, p = _check(y, p)
    ks, ks_thr = _ks_parts(y, p)
    auc = roc_auc(y, p)
    return {
        "n": int(len(y)), "positive_rate": float(y.mean()), "mean_pred": float(p.mean()),
        "roc_auc": auc, "gini": 2 * auc - 1, "ks": ks, "ks_threshold": ks_thr,
        "brier": brier(y, p), "log_loss": log_loss(y, p), "ece": ece(y, p, ece_bins),
    }


# ---------------------------------------------------------------------------
# Yeniden örnekleme (bootstrap)
# ---------------------------------------------------------------------------
def _resample_indices(n: int, n_boot: int, random_state: int):
    rng = np.random.default_rng(random_state)
    for _ in range(n_boot):
        yield rng.integers(0, n, n)


def bootstrap_ci(y, p, metrics: Mapping[str, MetricFn], n_boot: int = 1000, alpha: float = 0.05,
                 random_state: int = 42) -> dict:
    """Her ölçüt için nokta değer ve %(1−alpha) yüzdelik aralık. Tüm ölçütler aynı örneklemleri kullanır."""
    y, p = _check(y, p)
    point = {k: f(y, p) for k, f in metrics.items()}
    stats = {k: [] for k in metrics}
    for idx in _resample_indices(len(y), n_boot, random_state):
        yb, pb = y[idx], p[idx]
        if yb.min() == yb.max():      # tek sınıflı örneklem (çok küçük kümelerde) atlanır
            continue
        for k, f in metrics.items():
            stats[k].append(f(yb, pb))
    out = {}
    for k, vals in stats.items():
        lo, hi = np.percentile(vals, [100 * alpha / 2, 100 * (1 - alpha / 2)])
        out[k] = {"value": float(point[k]), "ci_low": float(lo), "ci_high": float(hi),
                  "n_boot": len(vals), "alpha": alpha}
    return out


def paired_bootstrap_diff(y, p1, p2, metrics: Mapping[str, MetricFn], n_boot: int = 1000,
                          alpha: float = 0.05, random_state: int = 42) -> dict:
    """İki skorun (ör. model ve kurum notu) aynı örneklemlerdeki farkı: ölçüt(p1) − ölçüt(p2).

    share_diff_le_0: farkın ≤ 0 çıktığı örneklem payı (H4 için tek yönlü bootstrap p-değeri yaklaşığı).
    """
    y, p1 = _check(y, p1)
    _, p2 = _check(y, p2)
    point = {k: (f(y, p1), f(y, p2)) for k, f in metrics.items()}
    diffs = {k: [] for k in metrics}
    for idx in _resample_indices(len(y), n_boot, random_state):
        yb = y[idx]
        if yb.min() == yb.max():
            continue
        for k, f in metrics.items():
            diffs[k].append(f(yb, p1[idx]) - f(yb, p2[idx]))
    out = {}
    for k, vals in diffs.items():
        vals = np.asarray(vals)
        lo, hi = np.percentile(vals, [100 * alpha / 2, 100 * (1 - alpha / 2)])
        out[k] = {"value_1": float(point[k][0]), "value_2": float(point[k][1]),
                  "diff": float(point[k][0] - point[k][1]), "ci_low": float(lo), "ci_high": float(hi),
                  "share_diff_le_0": float((vals <= 0).mean()), "n_boot": len(vals), "alpha": alpha}
    return out


# ---------------------------------------------------------------------------
# Eğri verileri (şekiller için)
# ---------------------------------------------------------------------------
def roc_points(y, p) -> pd.DataFrame:
    y, p = _check(y, p)
    fpr, tpr, thr = roc_curve(y, p, drop_intermediate=True)
    return pd.DataFrame({"fpr": fpr, "tpr": tpr, "threshold": thr})


def ks_points(y, p, n_grid: int = 500) -> pd.DataFrame:
    """Skor ızgarasında ödenen (y=0) ve batık (y=1) kredilerin kümülatif dağılımları."""
    y, p = _check(y, p)
    grid = np.unique(np.quantile(p, np.linspace(0, 1, n_grid)))
    good, bad = np.sort(p[y == 0]), np.sort(p[y == 1])
    return pd.DataFrame({
        "score": grid,
        "cdf_good": np.searchsorted(good, grid, side="right") / len(good),
        "cdf_bad": np.searchsorted(bad, grid, side="right") / len(bad),
    })
