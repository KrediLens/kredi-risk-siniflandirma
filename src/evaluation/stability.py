"""KrediLens — T7.1 kararlılık: dondurulmuş model ve eşiklerle 2014'ün dört çeyreği.

Yöntem (CLAUDE.md T7.1):
  - Model ve eşikler dondurulmuştur: models/artifacts/model_card.json (dosya SHA-256'sı ve `thresholds`). Bu betik
    hiçbir şeyi seçmez ve uydurmaz; yalnızca dondurulmuş modeli çeyrek çeyrek ölçer.
  - Çeyrekler issue_d'den: Ç1 = Ocak–Mart, Ç2 = Nisan–Haziran, Ç3 = Temmuz–Eylül, Ç4 = Ekim–Aralık 2014.
  - Her çeyrekte: kayıt sayısı, batık oranı, ROC-AUC ve KS (1.000 yeniden örneklem, %95 yüzdelik aralık,
    random_state=42), grup payları ve gözlenen batık oranları (arka uçtaki kural: p < düşük → Düşük,
    p < yüksek → Orta, değilse Yüksek). Bilgi için: Brier, ECE, ortalama kalibre olasılık − gözlenen oran,
    Yüksek/Düşük batık oranı katı (H5 oranı; karar testte verilir).
  - Dikkat: hiçbir çeyrek tamamen dış veri değildir. Ç1–Ç2 doğrulama A'dadır (Platt kalibratörü burada uyduruldu,
    ağaç sayısı burada erken durdurmayla seçildi); Ç3–Ç4 doğrulama B'dedir (eşikler burada seçildi). Bu yüzden
    sonuç "seçimlerin yapıldığı yılda zaman içinde tutarlılık" olarak okunmalıdır, test başarımı olarak değil.
Test kümesi açılmaz: veri yalnızca load_split("valid") ile okunur (kilitli yolları reddeder).

Kullanım:
    python -m src.evaluation.stability [--n-boot 1000]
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

from src.data.leakage import DATE_COL
from src.evaluation.metrics import bootstrap_ci, brier, ece, ks_statistic, roc_auc
from src.evaluation.profit import GROUPS, group_table, h5_check, load_model
from src.models.calibrate import MODEL_CARD_JSON
from src.models.preprocessing import PROJECT_ROOT, load_split
from src.models.train_gbm import FIG_DIR, INK2, MUTED, REPORTS, TAB_DIR, TR_AXIS, git_commit, tr_num

RANDOM_STATE = 42
ALPHA = 0.05
YEAR = 2014
QUARTERS = ["Ç1", "Ç2", "Ç3", "Ç4"]
QUARTER_PART = {"Ç1": "A", "Ç2": "A", "Ç3": "B", "Ç4": "B"}   # CLAUDE.md Bölüm 2: A = Ocak–Haziran, B = Temmuz–Aralık
GROUP_COLORS = {"Düşük": "#1baf7a", "Orta": "#e3a21a", "Yüksek": "#d6453d"}
C_A, C_B = MUTED, "#2a78d6"
POOLED_TOL = 1e-9
OUT_JSON = REPORTS / "stability_metrics.json"
OUT_QUARTERS = TAB_DIR / "stability_quarters.csv"
OUT_GROUPS = TAB_DIR / "stability_groups.csv"
OUT_FIG = FIG_DIR / "stability_quarters.png"
RISK_GROUPS_CSV = TAB_DIR / "risk_groups.csv"   # T5.3 çıktısı; Ç3+Ç4 birleşimi bununla örtüşmeli


# ---------------------------------------------------------------------------
# Çeyrekler ve ölçütler
# ---------------------------------------------------------------------------
def assign_quarter(issue, year: int = YEAR) -> np.ndarray:
    """issue_d → "Ç1".."Ç4". Yalnızca verilen yıla (2014) uygulanır."""
    d = pd.to_datetime(pd.Series(issue))
    if d.isna().any():
        raise ValueError("issue_d'de eksik ya da çözümlenemeyen tarih var")
    if not (d.dt.year == year).all():
        raise ValueError(f"Çeyrek ataması yalnızca {year} doğrulama kümesine uygulanır")
    return np.array(QUARTERS)[d.dt.quarter.to_numpy() - 1]


def quarter_metrics(y, p, amount, low: float, high: float, n_boot: int = 1000,
                    random_state: int = RANDOM_STATE) -> tuple[dict, pd.DataFrame]:
    """Tek çeyrek: ayırt etme (aralıklı), kalibrasyon özeti ve grup tablosu."""
    y = np.asarray(y).astype(int)
    p = np.asarray(p, float)
    ci = bootstrap_ci(y, p, {"roc_auc": roc_auc, "ks": ks_statistic}, n_boot=n_boot, alpha=ALPHA,
                      random_state=random_state)
    tab = group_table(y, p, amount, low, high)
    h5 = h5_check(tab)
    row = {
        "n": int(len(y)), "default_rate": float(y.mean()), "mean_pred": float(p.mean()),
        "calibration_gap": float(p.mean() - y.mean()),
        "roc_auc": ci["roc_auc"]["value"], "roc_auc_ci_low": ci["roc_auc"]["ci_low"],
        "roc_auc_ci_high": ci["roc_auc"]["ci_high"],
        "ks": ci["ks"]["value"], "ks_ci_low": ci["ks"]["ci_low"], "ks_ci_high": ci["ks"]["ci_high"],
        "n_boot": int(ci["roc_auc"]["n_boot"]),
        "brier": brier(y, p), "ece": ece(y, p),
        "h5_ratio_info": h5["ratio"],
    }
    for _, g in tab.iterrows():
        row[f"share_{g['group']}"] = float(g["share"])
        row[f"default_rate_{g['group']}"] = float(g["observed_default_rate"])
    return row, tab


def evaluate_quarters(df: pd.DataFrame, low: float, high: float, n_boot: int = 1000,
                      random_state: int = RANDOM_STATE) -> tuple[pd.DataFrame, pd.DataFrame]:
    """df sütunları: quarter, y, p, amount. Dönüş: (çeyrek tablosu, çeyrek × grup tablosu)."""
    rows, groups = [], []
    for q in QUARTERS:
        part = df[df["quarter"] == q]
        if part.empty:
            raise ValueError(f"{q} çeyreğinde kayıt yok")
        row, tab = quarter_metrics(part["y"], part["p"], part["amount"], low, high, n_boot, random_state)
        rows.append({"quarter": q, "valid_part": QUARTER_PART[q], **row})
        groups.append(tab.assign(quarter=q, valid_part=QUARTER_PART[q]))
    gt = pd.concat(groups, ignore_index=True)
    gt = gt[["quarter", "valid_part", *[c for c in gt.columns if c not in ("quarter", "valid_part")]]]
    return pd.DataFrame(rows), gt


def spread(qt: pd.DataFrame) -> dict:
    """Çeyrekler arası yayılım (en büyük − en küçük) ve ROC-AUC aralıklarının ortak bölgesi."""
    out = {k: {"min": float(qt[k].min()), "max": float(qt[k].max()), "range": float(qt[k].max() - qt[k].min())}
           for k in ["roc_auc", "ks", "default_rate", "calibration_gap",
                     *[f"share_{g}" for g in GROUPS], *[f"default_rate_{g}" for g in GROUPS]]}
    lo, hi = float(qt["roc_auc_ci_low"].max()), float(qt["roc_auc_ci_high"].min())
    out["roc_auc_ci_common"] = {"low": lo, "high": hi, "all_intervals_overlap": bool(lo <= hi)}
    return out


def pooled_check(df: pd.DataFrame, low: float, high: float, ref_csv: Path = RISK_GROUPS_CSV) -> dict:
    """Ç3+Ç4 (= doğrulama B) birleşik grup tablosu T5.3'teki risk_groups.csv (valid_B) ile aynı olmalı."""
    if not ref_csv.exists():
        return {"checked": False, "reason": f"{ref_csv.name} yok"}
    b = df[df["valid_part"] == "B"]
    mine = group_table(b["y"], b["p"], b["amount"], low, high).set_index("group")
    ref = pd.read_csv(ref_csv).query("set == 'valid_B'").set_index("group").reindex(GROUPS)
    diffs = {c: float((mine[c] - ref[c]).abs().max()) for c in ["n", "share", "observed_default_rate", "mean_pred"]}
    return {"checked": True, "reference": f"reports/tables/{ref_csv.name} (valid_B)", "max_abs_diff": diffs,
            "tolerance": POOLED_TOL, "matches": bool(max(diffs.values()) <= POOLED_TOL)}


# ---------------------------------------------------------------------------
# Veri
# ---------------------------------------------------------------------------
def scored_quarters(model) -> pd.DataFrame:
    """2014 doğrulama kümesi: dondurulmuş modelle kalibre olasılık ve çeyrek etiketi."""
    X, y = load_split("valid")
    q = assign_quarter(X[DATE_COL])
    return pd.DataFrame({"quarter": q, "valid_part": [QUARTER_PART[v] for v in q],
                         "y": y.to_numpy().astype(int), "p": model.predict_proba(X)[:, 1],
                         "amount": pd.to_numeric(X["loan_amnt"], errors="coerce").to_numpy(float)})


# ---------------------------------------------------------------------------
# Şekil
# ---------------------------------------------------------------------------
def _pct(v: float, nd: int = 1) -> str:
    return f"%{tr_num(100 * v, nd)}"


def plot_stability(qt: pd.DataFrame, gt: pd.DataFrame, auc_all: float, path: Path) -> None:
    fig, axes = plt.subplots(1, 3, figsize=(15, 4.4))
    x = np.arange(len(QUARTERS))

    # 1) ROC-AUC ve %95 aralık
    ax = axes[0]
    for i, r in qt.iterrows():
        c = C_A if r["valid_part"] == "A" else C_B
        ax.errorbar(i, r["roc_auc"], yerr=[[r["roc_auc"] - r["roc_auc_ci_low"]], [r["roc_auc_ci_high"] - r["roc_auc"]]],
                    fmt="o", color=c, ecolor=c, elinewidth=2, capsize=4, markersize=7)
        ax.annotate(tr_num(r["roc_auc"], 3), (i, r["roc_auc_ci_high"]), xytext=(0, 4), textcoords="offset points",
                    ha="center", color=INK2, fontsize=9)
    ax.axhline(auc_all, color=INK2, lw=1, ls="--")
    ax.annotate(f"2014 tümü {tr_num(auc_all, 3)}", (-0.45, auc_all), xytext=(0, 3),
                textcoords="offset points", ha="left", va="bottom", color=INK2, fontsize=8)
    ax.set_xticks(x, QUARTERS)
    ax.set_xlim(-0.5, len(QUARTERS) - 0.5)
    lo, hi = qt["roc_auc_ci_low"].min(), qt["roc_auc_ci_high"].max()
    ax.set_ylim(lo - 0.15 * (hi - lo), hi + 0.15 * (hi - lo))
    ax.set_title("ROC-AUC ve %95 aralık")
    ax.yaxis.set_major_formatter(TR_AXIS)
    ax.plot([], [], "o", color=C_A, label="Doğrulama A (kalibratör)")
    ax.plot([], [], "o", color=C_B, label="Doğrulama B (eşikler)")
    ax.legend(loc="upper center", bbox_to_anchor=(0.5, -0.08), ncol=2, fontsize=8)

    # 2) Grup payları (yığılmış)
    ax = axes[1]
    bottom = np.zeros(len(QUARTERS))
    for g in GROUPS:
        v = 100 * qt[f"share_{g}"].to_numpy()
        ax.bar(x, v, bottom=bottom, color=GROUP_COLORS[g], width=0.6, label=g, edgecolor="white", linewidth=0.8)
        for i, (b, h) in enumerate(zip(bottom, v)):
            if h >= 4:
                ax.text(i, b + h / 2, _pct(h / 100), ha="center", va="center", color="white", fontsize=8.5)
        bottom += v
    ax.set_xticks(x, QUARTERS)
    ax.set_ylim(0, 100)
    ax.set_ylabel("Kredi payı (%)")
    ax.set_title("Grup payları")
    ax.yaxis.set_major_formatter(TR_AXIS)
    ax.legend(loc="upper center", bbox_to_anchor=(0.5, -0.08), ncol=3, fontsize=8)

    # 3) Grup batık oranları (gözlenen; ortalama kalibre olasılık kesikli)
    ax = axes[2]
    for g in GROUPS:
        s = gt[gt["group"] == g].set_index("quarter").reindex(QUARTERS)
        ax.plot(x, 100 * s["observed_default_rate"], "-o", color=GROUP_COLORS[g], lw=2, label=f"{g}: gözlenen")
        ax.plot(x, 100 * s["mean_pred"], "--", color=GROUP_COLORS[g], lw=1, alpha=0.8)
        ax.annotate(_pct(s["observed_default_rate"].iloc[-1]), (x[-1], 100 * s["observed_default_rate"].iloc[-1]),
                    xytext=(6, 0), textcoords="offset points", va="center", color=INK2, fontsize=8.5)
    ax.plot([], [], "--", color=INK2, lw=1, label="ortalama kalibre olasılık")
    ax.set_xticks(x, QUARTERS)
    ax.set_xlim(-0.3, len(QUARTERS) - 0.4)
    ax.set_ylim(0, None)
    ax.set_ylabel("Batık oranı (%)")
    ax.set_title("Gruplarda batık oranı")
    ax.yaxis.set_major_formatter(TR_AXIS)
    ax.legend(loc="upper center", bbox_to_anchor=(0.5, -0.08), ncol=2, fontsize=8)

    fig.suptitle(f"Dondurulmuş model, 2014 çeyrekleri (Ç1–Ç2 = doğrulama A, Ç3–Ç4 = doğrulama B; hiçbiri tamamen dış "
                 f"veri değil)", x=0.01, ha="left", fontsize=12, fontweight="bold")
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
    low, high = float(th["low"]), float(th["high"])

    df = scored_quarters(model)
    qt, gt = evaluate_quarters(df, low, high, n_boot=n_boot, random_state=RANDOM_STATE)
    auc_all = roc_auc(df["y"], df["p"])
    pooled = pooled_check(df, low, high)
    if pooled.get("checked") and not pooled["matches"]:
        raise RuntimeError(f"Ç3+Ç4 grup tablosu risk_groups.csv (valid_B) ile uyuşmuyor: {pooled['max_abs_diff']}")

    qt.to_csv(OUT_QUARTERS, index=False, encoding="utf-8")
    gt.to_csv(OUT_GROUPS, index=False, encoding="utf-8")
    plot_stability(qt, gt, auc_all, OUT_FIG)

    rep = {
        "task": "T7.1 Kararlılık: dondurulmuş model, 2014 çeyrekleri",
        "git_commit": git_commit(),
        "generated_on": date.today().isoformat(),
        "model": {"version": card["model_version"], "file": card["model_file"], "sha256": sha,
                  "freeze_manifest_sha256": (card.get("frozen") or {}).get("manifest_sha256")},
        "frozen_thresholds": {"low": low, "high": high},
        "protocol": {
            "quarters": {"Ç1": "Ocak–Mart", "Ç2": "Nisan–Haziran", "Ç3": "Temmuz–Eylül", "Ç4": "Ekim–Aralık"},
            "quarter_to_valid_part": QUARTER_PART,
            "groups": "p < low → Düşük; p < high → Orta; değilse Yüksek (arka uçla aynı)",
            "ci": f"yüzdelik %95, {n_boot} yeniden örneklem, random_state={RANDOM_STATE} (her çeyrekte aynı tohum)",
            "group_principal": "principal_share loan_amnt ile (model kümesinden; parasal dosya okunmadı)",
            "ece": "10 eşit genişlikte kutu",
        },
        "overall_2014": {"n": int(len(df)), "default_rate": float(df["y"].mean()), "roc_auc": auc_all,
                         "ks": ks_statistic(df["y"], df["p"])},
        "quarters": qt.to_dict(orient="records"),
        "groups": gt.to_dict(orient="records"),
        "spread_across_quarters": spread(qt),
        "pooled_check_B": pooled,
        "notes": [
            "Hiçbir çeyrek tamamen dış veri değildir: Ç1–Ç2'de Platt kalibratörü uyduruldu ve erken durdurma yapıldı, "
            "Ç3–Ç4'te eşikler seçildi. Sonuçlar seçimlerin yapıldığı yılda zaman içi tutarlılığı gösterir.",
            "h5_ratio_info yalnızca bilgi içindir; H5 kararı test kümesinde (T8.1) verilir.",
            "Alt eşik kuralının (%7) çeyrek bazında denetimi T7.3'tedir; burada yalnızca oranlar raporlanır.",
            "principal_share loan_amnt ile hesaplandı; T5.3 tablosu (risk_groups.csv) funded_amnt kullanır, bu sütun "
            "dışında Ç3+Ç4 birleşimi T5.3 ile birebir aynıdır (pooled_check_B).",
        ],
        "data": {"test_set_opened": False, "splits_read": ["valid"]},
        "outputs": {"quarters": f"reports/tables/{OUT_QUARTERS.name}", "groups": f"reports/tables/{OUT_GROUPS.name}",
                    "figure": f"reports/figures/{OUT_FIG.name}"},
        "seconds": round(time.time() - t0, 1),
    }
    OUT_JSON.write_text(json.dumps(rep, indent=2, ensure_ascii=False), encoding="utf-8")

    print(f"2014 tümü: n={len(df)}  ROC-AUC {auc_all:.4f}  ({rep['seconds']} sn)")
    for _, r in qt.iterrows():
        print(f"{r['quarter']} ({r['valid_part']}): n={r['n']}  batık {r['default_rate']:.4f}  "
              f"ROC-AUC {r['roc_auc']:.4f} [{r['roc_auc_ci_low']:.4f}; {r['roc_auc_ci_high']:.4f}]  "
              f"KS {r['ks']:.4f} [{r['ks_ci_low']:.4f}; {r['ks_ci_high']:.4f}]  "
              + "  ".join(f"{g} {r[f'share_{g}']:.3f}/{r[f'default_rate_{g}']:.3f}" for g in GROUPS))
    print(f"Ç3+Ç4 ↔ risk_groups.csv (valid_B): {pooled}")
    print(f"Yazıldı: {OUT_JSON.relative_to(PROJECT_ROOT)}")


if __name__ == "__main__":
    ap = argparse.ArgumentParser(description="KrediLens T7.1 çeyreklik kararlılık")
    ap.add_argument("--card", type=Path, default=MODEL_CARD_JSON)
    ap.add_argument("--n-boot", type=int, default=1000)
    a = ap.parse_args()
    main(a.card, a.n_boot)
