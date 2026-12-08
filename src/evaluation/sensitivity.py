"""KrediLens — T7.3 eşik duyarlılığı: kayıp oranı (LGD) varsayımı ve alt eşik kuralının çeyrek bazında denetimi.

Yöntem (CLAUDE.md T7.3; hiçbir eşik ya da model değişmez, yalnızca raporlanır):
  a) LGD duyarlılığı — LGD ∈ {0,40; 0,50; 0,60; 0,70} + dondurulmuş eğitim değeri (kart, eğitimden yeniden
     hesaplanıp denetlenir). Ana küme doğrulama B (eşiklerin seçildiği küme); T5.3 ile aynı ızgara ve kural
     (profit_curve, select_high: net kârı en yüksek eşik, eşitlikte büyük eşik). Her LGD için:
       en kârlı üst eşik, red oranı, net kâr; dondurulmuş üst eşikteki red oranı ve net kâr;
       seçili eşikteki fark = net kâr(en kârlı) − net kâr(dondurulmuş) ≥ 0 (eşiği değiştirmemenin maliyeti);
       tümünü kabul kârı ve fark; en iyiye NEAR_OPT_TOL $ yakın eşik aralığı.
     Doğrulama A yalnızca bilgi: dondurulmuş eşikte net kâr ve tümünü kabul farkı.
  b) Alt eşik kuralı — dondurulmuş düşük eşikle her 2014 çeyreğinde Düşük grubun (p < düşük) batık oranı,
     %95 aralık (1.000 yeniden örneklem, çeyrek içinden, random_state=42) ve "%7'nin altında mı" denetimi.
     Bilgi için: kural o çeyrekte ayrı uygulansaydı seçilecek düşük eşik (select_low, dondurulmuş üst eşik sınır).
Parasal tutarlar yalnızca data/benchmark/monetary_*.parquet'ten (id ile, tahminden sonra). Test kümesi açılmaz.

Kullanım:
    python -m src.evaluation.sensitivity [--n-boot 1000]
"""
from __future__ import annotations

import argparse
import json
import time
from datetime import date
from pathlib import Path

import matplotlib.pyplot as plt
import numpy as np
import pandas as pd

from src.evaluation.compare import frozen_lgd, scored_validation
from src.evaluation.metrics import _resample_indices
from src.evaluation.profit import (
    LOW_GROUP_MAX_RATE, NEAR_OPT_TOL, load_model, profit_curve, select_high, select_low, threshold_grid,
)
from src.evaluation.stability import QUARTER_PART, QUARTERS, scored_quarters
from src.models.calibrate import MODEL_CARD_JSON
from src.models.preprocessing import PROJECT_ROOT
from src.models.train_gbm import FIG_DIR, INK2, MUTED, REPORTS, TAB_DIR, TR_AXIS, git_commit, tr_num

RANDOM_STATE = 42
ALPHA = 0.05
LGD_GRID = [0.40, 0.50, 0.60, 0.70]
LGD_COLORS = {0.40: "#9ec5f0", 0.50: "#5b9be0", 0.60: "#2a6fc4", 0.70: "#1a4a8a"}
C_FROZEN, C_WARN, C_OK = "#1baf7a", "#d6453d", MUTED
OUT_JSON = REPORTS / "sensitivity_metrics.json"
OUT_LGD = TAB_DIR / "threshold_sensitivity.csv"
OUT_LOW = TAB_DIR / "low_rule_quarters.csv"
OUT_FIG = FIG_DIR / "threshold_sensitivity.png"


# ---------------------------------------------------------------------------
# a) LGD duyarlılığı
# ---------------------------------------------------------------------------
def _at(curve: pd.DataFrame, t: float) -> pd.Series:
    row = curve.loc[np.isclose(curve["threshold"], t, rtol=0, atol=1e-12)]
    if row.empty:
        raise ValueError(f"Eşik {t} ızgarada yok")
    return row.iloc[0]


def lgd_row(y, p, income, amount, lgd: float, t_frozen: float, grid) -> tuple[dict, pd.DataFrame]:
    """Tek LGD: en kârlı üst eşik ve dondurulmuş eşikle karşılaştırma."""
    curve = profit_curve(y, p, income, amount, lgd, grid)
    t_best = select_high(curve)
    best, frz, allin = _at(curve, t_best), _at(curve, t_frozen), _at(curve, 1.0)
    near = curve.loc[curve["net_profit"] >= best["net_profit"] - NEAR_OPT_TOL, "threshold"]
    return {
        "lgd": float(lgd),
        "best_threshold": t_best, "best_reject_rate": float(best["reject_rate"]),
        "best_net_profit": float(best["net_profit"]),
        "frozen_threshold": float(t_frozen), "frozen_reject_rate": float(frz["reject_rate"]),
        "frozen_net_profit": float(frz["net_profit"]),
        "gap_best_minus_frozen": float(best["net_profit"] - frz["net_profit"]),
        "accept_all_net_profit": float(allin["net_profit"]),
        "frozen_minus_accept_all": float(frz["net_profit"] - allin["net_profit"]),
        "best_minus_accept_all": float(best["net_profit"] - allin["net_profit"]),
        "best_is_accept_all": bool(t_best >= 1.0),
        "near_optimal_low": float(near.min()), "near_optimal_high": float(near.max()),
        "frozen_in_near_optimal": bool(near.min() <= t_frozen <= near.max()),
    }, curve


def frozen_only_row(y, p, income, amount, lgd: float, t_frozen: float) -> dict:
    """Bilgi kümesi (A): yalnızca dondurulmuş eşik ve tümünü kabul (seçim yapılmaz)."""
    curve = profit_curve(y, p, income, amount, lgd, [t_frozen, 1.0])
    frz, allin = curve.iloc[0], curve.iloc[1]
    return {"lgd": float(lgd), "frozen_threshold": float(t_frozen), "frozen_reject_rate": float(frz["reject_rate"]),
            "frozen_net_profit": float(frz["net_profit"]), "accept_all_net_profit": float(allin["net_profit"]),
            "frozen_minus_accept_all": float(frz["net_profit"] - allin["net_profit"])}


def lgd_sensitivity(B: pd.DataFrame, A: pd.DataFrame, lgds, t_frozen: float
                    ) -> tuple[pd.DataFrame, dict[float, pd.DataFrame]]:
    grid = threshold_grid(B["p"])
    if not np.isclose(grid, t_frozen, rtol=0, atol=1e-12).any():
        grid = np.unique(np.append(grid, t_frozen))
    rows, curves = [], {}
    for lgd in lgds:
        r, c = lgd_row(B["y"], B["p"], B["income"], B["funded_amnt"], lgd, t_frozen, grid)
        a = frozen_only_row(A["y"], A["p"], A["income"], A["funded_amnt"], lgd, t_frozen)
        rows.append({**r, **{f"A_{k}": v for k, v in a.items() if k not in ("lgd", "frozen_threshold")}})
        curves[float(lgd)] = c
    return pd.DataFrame(rows), curves


# ---------------------------------------------------------------------------
# b) Alt eşik kuralı, çeyrek bazında
# ---------------------------------------------------------------------------
def low_rate_ci(y, p, t_low: float, n_boot: int = 1000, random_state: int = RANDOM_STATE,
                alpha: float = ALPHA) -> tuple[float, float, float, int]:
    """Düşük grubun (p < düşük) batık oranı ve %95 yüzdelik aralığı (çeyrek içinden yeniden örnekleme)."""
    y = np.asarray(y).astype(int)
    low = np.asarray(p, float) < t_low
    if not low.any():
        return float("nan"), float("nan"), float("nan"), 0
    point = float(y[low].mean())
    vals = []
    for idx in _resample_indices(len(y), n_boot, random_state):
        m = low[idx]
        if m.any():
            vals.append(y[idx][m].mean())
    lo, hi = np.percentile(vals, [100 * alpha / 2, 100 * (1 - alpha / 2)])
    return point, float(lo), float(hi), len(vals)


def low_rule_quarters(df: pd.DataFrame, t_low: float, t_high: float, n_boot: int = 1000,
                      random_state: int = RANDOM_STATE, max_rate: float = LOW_GROUP_MAX_RATE) -> pd.DataFrame:
    """df sütunları: quarter, y, p."""
    rows = []
    for q in QUARTERS:
        part = df[df["quarter"] == q]
        if part.empty:
            raise ValueError(f"{q} çeyreğinde kayıt yok")
        y, p = part["y"].to_numpy(), part["p"].to_numpy()
        rate, lo, hi, nb = low_rate_ci(y, p, t_low, n_boot, random_state)
        t_q = select_low(y, p, t_high, threshold_grid(p), max_rate)
        rows.append({
            "quarter": q, "valid_part": QUARTER_PART[q], "n": int(len(part)),
            "low_threshold_frozen": float(t_low), "low_n": int((p < t_low).sum()),
            "low_share": float((p < t_low).mean()),
            "low_default_rate": rate, "low_default_rate_ci_low": lo, "low_default_rate_ci_high": hi, "n_boot": nb,
            "max_rate": max_rate, "rule_met": bool(rate < max_rate),
            "ci_entirely_below": bool(hi < max_rate), "ci_entirely_above": bool(lo >= max_rate),
            "low_threshold_if_selected_here": t_q,
        })
    return pd.DataFrame(rows)


# ---------------------------------------------------------------------------
# Şekil
# ---------------------------------------------------------------------------
def plot_sensitivity(tab: pd.DataFrame, curves: dict, low: pd.DataFrame, lgd_frozen: float, t_frozen: float,
                     path: Path) -> None:
    fig, (ax1, ax2) = plt.subplots(1, 2, figsize=(14, 4.8), gridspec_kw={"width_ratios": [1.6, 1]})
    for lgd, c in curves.items():
        is_frozen = np.isclose(lgd, lgd_frozen)
        color = C_FROZEN if is_frozen else LGD_COLORS.get(round(lgd, 2), INK2)
        cc = c[c["threshold"] < 1.0]
        label = f"LGD {tr_num(lgd, 4 if is_frozen else 2)}" + (" (dondurulmuş)" if is_frozen else "")
        ax1.plot(cc["threshold"], cc["net_profit"], color=color, lw=2.2 if is_frozen else 1.5, label=label)
        r = tab.loc[np.isclose(tab["lgd"], lgd)].iloc[0]
        if not r["best_is_accept_all"]:
            ax1.scatter([r["best_threshold"]], [r["best_net_profit"]], color=color, s=40, zorder=3,
                        edgecolor="white", linewidth=1.2)
    ax1.set_xlim(0.15, 0.55)
    vis = pd.concat([c[(c["threshold"] >= 0.15) & (c["threshold"] <= 0.55)]["net_profit"] for c in curves.values()])
    ax1.set_ylim(vis.min() - 2, vis.max() + 2)
    ax1.axvline(t_frozen, color=INK2, lw=1, ls="--")
    ax1.annotate(f"dondurulmuş üst eşik {tr_num(t_frozen, 4)}", (t_frozen, ax1.get_ylim()[0]), xytext=(4, 6),
                 textcoords="offset points", color=INK2, fontsize=8)
    ax1.set_xlabel("Üst eşik (p ≥ eşik → red)")
    ax1.set_ylabel("Net kâr (\\$ / 1.000 \\$)")
    ax1.set_title("Kâr eğrisi, kayıp oranına göre (doğrulama B; nokta = en kârlı)")
    ax1.xaxis.set_major_formatter(TR_AXIS)
    ax1.yaxis.set_major_formatter(TR_AXIS)
    ax1.legend(loc="upper center", bbox_to_anchor=(0.5, -0.14), fontsize=8, ncol=5)

    x = np.arange(len(low))
    for i, r in low.iterrows():
        c = C_OK if r["rule_met"] else C_WARN
        ax2.errorbar(i, 100 * r["low_default_rate"],
                     yerr=[[100 * (r["low_default_rate"] - r["low_default_rate_ci_low"])],
                           [100 * (r["low_default_rate_ci_high"] - r["low_default_rate"])]],
                     fmt="o", color=c, ecolor=c, elinewidth=2, capsize=4, markersize=7)
        ax2.annotate(f"%{tr_num(100 * r['low_default_rate'], 2)}", (i, 100 * r["low_default_rate_ci_high"]),
                     xytext=(0, 4), textcoords="offset points", ha="center", color=INK2, fontsize=9)
    ax2.axhline(100 * LOW_GROUP_MAX_RATE, color=C_WARN, lw=1, ls="--")
    ax2.annotate(f"sınır %{tr_num(100 * LOW_GROUP_MAX_RATE, 0)}", (-0.45, 100 * LOW_GROUP_MAX_RATE), xytext=(0, 3),
                 textcoords="offset points", color=C_WARN, fontsize=8)
    ax2.set_xticks(x, [f"{q} ({p})" for q, p in zip(low["quarter"], low["valid_part"])])
    ax2.set_xlim(-0.5, len(low) - 0.5)
    ax2.set_ylabel("Düşük grubun batık oranı (%)")
    ax2.set_title(f"Alt eşik kuralı, çeyrek bazında (düşük {tr_num(low['low_threshold_frozen'].iloc[0], 4)})")
    ax2.yaxis.set_major_formatter(TR_AXIS)
    fig.tight_layout()
    fig.savefig(path, dpi=150)
    plt.close(fig)


# ---------------------------------------------------------------------------
# Ana akış
# ---------------------------------------------------------------------------
def main(card_path: Path, n_boot: int) -> None:
    for d in (FIG_DIR, TAB_DIR):
        d.mkdir(parents=True, exist_ok=True)
    t0 = time.time()
    model, card, sha = load_model(card_path)
    th = card.get("thresholds") or {}
    if "low" not in th or "high" not in th:
        raise RuntimeError("Model kartında eşik yok; önce `python -m src.evaluation.profit` (T5.3).")
    t_low, t_high = float(th["low"]), float(th["high"])
    lgd_frozen, lgd_check = frozen_lgd(card)

    parts = scored_validation(model)
    lgds = sorted({*LGD_GRID, lgd_frozen})
    tab, curves = lgd_sensitivity(parts["valid_B"], parts["valid_A"], lgds, t_high)
    tab.insert(1, "is_frozen_lgd", np.isclose(tab["lgd"], lgd_frozen))
    fr = tab.loc[tab["is_frozen_lgd"]].iloc[0]
    if not np.isclose(fr["best_threshold"], t_high, rtol=0, atol=1e-12):
        raise RuntimeError(f"Dondurulmuş LGD'de en kârlı eşik ({fr['best_threshold']}) kartla ({t_high}) uyuşmuyor")

    low = low_rule_quarters(scored_quarters(model), t_low, t_high, n_boot=n_boot, random_state=RANDOM_STATE)

    tab.to_csv(OUT_LGD, index=False, encoding="utf-8")
    low.to_csv(OUT_LOW, index=False, encoding="utf-8")
    plot_sensitivity(tab, curves, low, lgd_frozen, t_high, OUT_FIG)

    rep = {
        "task": "T7.3 Eşik duyarlılığı: kayıp oranı ve alt eşik kuralı (çeyrek bazında)",
        "git_commit": git_commit(),
        "generated_on": date.today().isoformat(),
        "model": {"version": card["model_version"], "file": card["model_file"], "sha256": sha,
                  "freeze_manifest_sha256": (card.get("frozen") or {}).get("manifest_sha256")},
        "frozen": {"thresholds": {"low": t_low, "high": t_high}, "lgd": lgd_check},
        "protocol": {
            "lgd_grid": LGD_GRID, "selection_set": "valid_B (T5.3 ile aynı ızgara ve kural)",
            "high_rule": "net kârı en yüksek eşik; eşitlikte büyük eşik",
            "gap": "net kâr(en kârlı eşik) − net kâr(dondurulmuş eşik), $ / 1.000 $; ≥ 0",
            "near_optimal_tolerance": NEAR_OPT_TOL, "info_set": "valid_A (yalnızca dondurulmuş eşik)",
            "low_rule": f"Düşük grup (p < düşük) batık oranı < {LOW_GROUP_MAX_RATE}; çeyrek bazında, %95 aralık "
                        f"({n_boot} yeniden örneklem, random_state={RANDOM_STATE})",
        },
        "lgd_sensitivity": tab.to_dict(orient="records"),
        "low_rule_quarters": low.to_dict(orient="records"),
        "summary": {
            "best_threshold_range": [float(tab["best_threshold"].min()), float(tab["best_threshold"].max())],
            "max_gap_best_minus_frozen": float(tab["gap_best_minus_frozen"].max()),
            "lgd_where_accept_all_best": tab.loc[tab["best_is_accept_all"], "lgd"].tolist(),
            "low_rule_failed_quarters": low.loc[~low["rule_met"], "quarter"].tolist(),
            "low_rule_ci_entirely_above_quarters": low.loc[low["ci_entirely_above"], "quarter"].tolist(),
        },
        "notes": [
            "Eşikler değişmez; bu tablo kayıp oranı varsayımının eşik seçimine etkisini gösterir.",
            "B eşiklerin seçildiği kümedir; B'deki kâr değerleri iyimser yanlıdır. A yalnızca bilgi içindir.",
            "Alt eşik kuralı T5.3'te B'nin tamamında sağlanmıştır; çeyrek bazında sağlanmaması model kartında "
            "sınırlılık olarak yazılır (T8.2).",
        ],
        "data": {"test_set_opened": False, "splits_read": ["train (LGD denetimi)", "valid"],
                 "monetary_files": ["data/benchmark/monetary_train.parquet", "data/benchmark/monetary_valid.parquet"]},
        "outputs": {"lgd": f"reports/tables/{OUT_LGD.name}", "low_rule": f"reports/tables/{OUT_LOW.name}",
                    "figure": f"reports/figures/{OUT_FIG.name}"},
        "seconds": round(time.time() - t0, 1),
    }
    OUT_JSON.write_text(json.dumps(rep, indent=2, ensure_ascii=False), encoding="utf-8")

    pd.set_option("display.width", 220)
    print(tab[["lgd", "best_threshold", "best_reject_rate", "best_net_profit", "frozen_reject_rate",
               "frozen_net_profit", "gap_best_minus_frozen", "accept_all_net_profit", "frozen_minus_accept_all",
               "near_optimal_low", "near_optimal_high", "A_frozen_minus_accept_all"]].round(4).to_string(index=False))
    print(low[["quarter", "low_n", "low_default_rate", "low_default_rate_ci_low", "low_default_rate_ci_high",
               "rule_met", "low_threshold_if_selected_here"]].round(4).to_string(index=False))
    print(f"Yazıldı: {OUT_JSON.relative_to(PROJECT_ROOT)}  ({rep['seconds']} sn)")


if __name__ == "__main__":
    ap = argparse.ArgumentParser(description="KrediLens T7.3 eşik duyarlılığı")
    ap.add_argument("--card", type=Path, default=MODEL_CARD_JSON)
    ap.add_argument("--n-boot", type=int, default=1000)
    a = ap.parse_args()
    main(a.card, a.n_boot)
