"""KrediLens — T6.2 parasal etki: dondurulmuş model ve eşiklerle üç kredi politikasının dolar karşılığı.

Politikalar (aynı kredi kümesinde):
  - tümünü kabul      : hiç red yok (karşılaştırma tabanı)
  - model             : p ≥ yüksek eşiği reddedilir (Yüksek grup)
  - kurum notu        : modelle AYNI red oranında, en kötü nottan (G) başlayarak; sınır sınıfta orantılı pay
Her politika için: kabul edilen anapara, sağlam kredilerden faiz geliri, batık kayıp (LGD varsayımıyla ve kredi başına
gerçekleşen anapara kaybıyla), net kâr; reddedilen kredilerde kaçınılan kayıp ve vazgeçilen gelir. Tanımlar T5.3 ile
aynıdır (src/evaluation/profit.py). Eşitlik: (model − tümünü kabul) net kârı = kaçınılan kayıp − vazgeçilen gelir.

Farklar için 1.000 eşli yeniden örnekleme (random_state=42); kurum notunun red oranı her örneklemde modelinkine
eşitlenir (T6.1 ile aynı kural). Model ve eşikler model kartından okunur; LGD eğitimden yeniden hesaplanıp kartla
denetlenir (src/evaluation/compare.py, frozen_lgd).

Prova kümeleri: doğrulama B (eşikler burada seçildi; kazanç iyimser) ve A (bilgi). Test kümesi açılmaz; testte
çalıştırma T8.1'de, docs/test_acilis_plani.md'deki sırayla yapılır.

Kullanım:
    python -m src.evaluation.monetary [--n-boot 1000]
"""
from __future__ import annotations

import argparse
import json
from datetime import date
from pathlib import Path

import matplotlib.pyplot as plt
import numpy as np
import pandas as pd

from src.data.leakage import BENCHMARK_COL
from src.evaluation.compare import frozen_lgd, scored_validation
from src.evaluation.metrics import _resample_indices
from src.evaluation.profit import PER, grade_reject_weights, load_model, model_reject_weights, realized_loss
from src.models.calibrate import MODEL_CARD_JSON
from src.models.preprocessing import PROJECT_ROOT
from src.models.train_gbm import FIG_DIR, INK2, REPORTS, TAB_DIR, TR_AXIS, git_commit, tr_num

RANDOM_STATE = 42
ALPHA = 0.05
POLICIES = ["accept_all", "model", "grade"]
POLICY_LABELS = {"accept_all": "Tümünü kabul", "model": "Model", "grade": "Kurum notu"}
C_AVOIDED, C_FOREGONE, C_NET = "#2a78d6", "#eb6834", "#1baf7a"
OUT_JSON = REPORTS / "monetary_metrics.json"


# ---------------------------------------------------------------------------
# Politika bileşenleri
# ---------------------------------------------------------------------------
def policy_components(y, income, amount, loss_realized, lgd: float, reject_w) -> dict:
    """Ağırlıklı red (0–1) ile bir politikanın dolar bileşenleri (toplam $) ve 1.000 $ anapara başına değerleri."""
    y = np.asarray(y).astype(int)
    income = np.asarray(income, float)
    amount = np.asarray(amount, float)
    loss_realized = np.asarray(loss_realized, float)
    w = np.asarray(reject_w, float)
    acc = 1 - w
    good, bad = (y == 0), (y == 1)
    total = amount.sum()
    out = {
        "n": int(len(y)), "principal_total": float(total),
        "reject_rate": float(w.mean()), "principal_rejected": float((w * amount).sum()),
        "n_rejected_bad": float((w * bad).sum()), "n_rejected_good": float((w * good).sum()),
        "interest_income": float((acc * income * good).sum()),
        "loss_assumed": float((acc * lgd * amount * bad).sum()),
        "loss_realized": float((acc * loss_realized * bad).sum()),
        "avoided_loss_assumed": float((w * lgd * amount * bad).sum()),
        "avoided_loss_realized": float((w * loss_realized * bad).sum()),
        "foregone_income": float((w * income * good).sum()),
    }
    out["net_profit_assumed"] = out["interest_income"] - out["loss_assumed"]
    out["net_profit_realized"] = out["interest_income"] - out["loss_realized"]
    out["per_1000"] = {k: PER * out[k] / total for k in
                       ("interest_income", "loss_assumed", "loss_realized", "avoided_loss_assumed",
                        "avoided_loss_realized", "foregone_income", "net_profit_assumed", "net_profit_realized")}
    acc_n = acc.sum()
    out["accepted_default_rate"] = float((acc * bad).sum() / acc_n) if acc_n else float("nan")
    return out


def policy_weights(p, grade, t_high: float) -> dict[str, np.ndarray]:
    w_model = model_reject_weights(p, t_high)
    return {"accept_all": np.zeros(len(w_model)), "model": w_model,
            "grade": grade_reject_weights(grade, float(w_model.mean()))}


def evaluate_policies(df: pd.DataFrame, lgd: float, t_high: float) -> dict:
    ws = policy_weights(df["p"], df[BENCHMARK_COL], t_high)
    return {k: policy_components(df["y"], df["income"], df["funded_amnt"], df["loss_realized"], lgd, w)
            for k, w in ws.items()}


def impact(pol: dict) -> dict:
    """Model kazancı: tümünü kabule ve kurum notuna göre (toplam $ ve 1.000 $ başına)."""
    out = {}
    for base in ("accept_all", "grade"):
        d = {}
        for k in ("net_profit_assumed", "net_profit_realized"):
            d[k] = pol["model"][k] - pol[base][k]
            d[f"{k}_per_1000"] = pol["model"]["per_1000"][k] - pol[base]["per_1000"][k]
        out[f"model_minus_{base}"] = d
    return out


def paired_bootstrap_gain(df: pd.DataFrame, lgd: float, t_high: float, n_boot: int = 1000,
                          random_state: int = RANDOM_STATE) -> pd.DataFrame:
    """1.000 $ başına net kâr kazancı (LGD varsayımıyla ve gerçekleşen kayıpla), eşli örneklemlerde."""
    y = df["y"].to_numpy().astype(int)
    p = df["p"].to_numpy(float)
    grade = df[BENCHMARK_COL].to_numpy()
    income = df["income"].to_numpy(float)
    amount = df["funded_amnt"].to_numpy(float)
    loss_r = df["loss_realized"].to_numpy(float)
    rows = []
    for idx in _resample_indices(len(y), n_boot, random_state):
        yb, ib, ab, lb = y[idx], income[idx], amount[idx], loss_r[idx]
        ws = policy_weights(p[idx], grade[idx], t_high)
        tot = ab.sum()
        good, bad = (yb == 0), (yb == 1)
        net = {}
        for k, w in ws.items():
            acc = 1 - w
            inc = (acc * ib * good).sum()
            net[(k, "assumed")] = PER * (inc - (acc * lgd * ab * bad).sum()) / tot
            net[(k, "realized")] = PER * (inc - (acc * lb * bad).sum()) / tot
        rows.append({"reject_rate": float(ws["model"].mean()),
                     **{f"model_minus_{b}_{m}": net[("model", m)] - net[(b, m)]
                        for b in ("accept_all", "grade") for m in ("assumed", "realized")}})
    return pd.DataFrame(rows)


def summarize_boot(boot: pd.DataFrame, alpha: float = ALPHA) -> dict:
    out = {}
    for c in boot.columns.drop("reject_rate"):
        v = boot[c].to_numpy()
        lo, hi = np.percentile(v, [100 * alpha / 2, 100 * (1 - alpha / 2)])
        out[c] = {"ci_low": float(lo), "ci_high": float(hi), "share_le_0": float((v <= 0).mean()),
                  "n_boot": int(len(v)), "alpha": alpha}
    return out


# ---------------------------------------------------------------------------
# Şekil
# ---------------------------------------------------------------------------
def plot_impact(pol: dict, set_label: str, path: Path) -> None:
    fig, (ax1, ax2) = plt.subplots(1, 2, figsize=(11, 4))
    x = np.arange(len(POLICIES))
    net = [pol[k]["per_1000"]["net_profit_assumed"] for k in POLICIES]
    ax1.bar(x, net, color=C_NET, width=0.6)
    for i, v in enumerate(net):
        ax1.annotate(f"{tr_num(v, 2)} $", (i, v), xytext=(0, 3), textcoords="offset points", ha="center",
                     color=INK2, fontsize=9)
    ax1.set_xticks(x, [POLICY_LABELS[k] for k in POLICIES])
    ax1.set_ylim(0, max(net) * 1.12)               # çubuklar sıfırdan başlar (farklar etiketlerde)
    ax1.set_title(f"Net kâr ({set_label})")
    ax1.set_ylabel("\\$ / 1.000 \\$ anapara")
    ax1.yaxis.set_major_formatter(TR_AXIS)

    xs = np.arange(2)
    avoided = [pol[k]["per_1000"]["avoided_loss_assumed"] for k in ("model", "grade")]
    foregone = [pol[k]["per_1000"]["foregone_income"] for k in ("model", "grade")]
    wdt = 0.36
    ax2.bar(xs - wdt / 2 - 0.01, avoided, width=wdt, color=C_AVOIDED, label="Kaçınılan batık kaybı")
    ax2.bar(xs + wdt / 2 + 0.01, foregone, width=wdt, color=C_FOREGONE, label="Vazgeçilen faiz geliri")
    for i in range(2):
        ax2.annotate(tr_num(avoided[i], 2), (i - wdt / 2 - 0.01, avoided[i]), xytext=(0, 3),
                     textcoords="offset points", ha="center", color=INK2, fontsize=9)
        ax2.annotate(tr_num(foregone[i], 2), (i + wdt / 2 + 0.01, foregone[i]), xytext=(0, 3),
                     textcoords="offset points", ha="center", color=INK2, fontsize=9)
    ax2.set_xticks(xs, ["Model", "Kurum notu"])
    ax2.set_title(f"Reddedilen kredilerin etkisi (aynı red oranı, {set_label})")
    ax2.set_ylabel("\\$ / 1.000 \\$ anapara")
    ax2.yaxis.set_major_formatter(TR_AXIS)
    ax2.set_ylim(0, max(avoided + foregone) * 1.35)  # açıklama kutusu çubuklara binmesin
    ax2.legend(loc="upper left", ncol=2)
    fig.tight_layout()
    fig.savefig(path, dpi=150)
    plt.close(fig)


# ---------------------------------------------------------------------------
# Ana akış
# ---------------------------------------------------------------------------
def main(card_path: Path, n_boot: int) -> None:
    for d in (FIG_DIR, TAB_DIR):
        d.mkdir(parents=True, exist_ok=True)
    model, card, sha = load_model(card_path)
    th = card.get("thresholds") or {}
    if "high" not in th:
        raise RuntimeError("Model kartında eşik yok; önce `python -m src.evaluation.profit` (T5.3).")
    t_high = float(th["high"])
    lgd, lgd_check = frozen_lgd(card)

    parts = scored_validation(model)
    results, rows = {}, []
    for name, df in parts.items():
        df = df.assign(loss_realized=realized_loss(df["funded_amnt"], df["total_rec_prncp"], df["recoveries"],
                                                   df["collection_recovery_fee"]))
        pol = evaluate_policies(df, lgd, t_high)
        boot = paired_bootstrap_gain(df, lgd, t_high, n_boot=n_boot)
        results[name] = {"policies": pol, "impact": impact(pol), "bootstrap_per_1000": summarize_boot(boot)}
        for k, v in pol.items():
            rows.append({"set": name, "policy": k, **{kk: vv for kk, vv in v.items() if kk != "per_1000"},
                         **{f"{kk}_per_1000": vv for kk, vv in v["per_1000"].items()}})
        tag = name.split("_")[1]
        plot_impact(pol, {"A": "doğrulama A", "B": "doğrulama B"}[tag], FIG_DIR / f"monetary_impact_{tag}.png")
    pd.DataFrame(rows).to_csv(TAB_DIR / "monetary_policies.csv", index=False, encoding="utf-8")

    rep = {
        "task": "T6.2 Parasal etki (doğrulamada prova)",
        "git_commit": git_commit(),
        "generated_on": date.today().isoformat(),
        "model": {"version": card["model_version"], "file": card["model_file"], "sha256": sha},
        "frozen": {"thresholds": th, "lgd": lgd_check},
        "definitions": {
            "interest_income": "kabul edilen sağlam kredilerde total_pymnt − funded_amnt",
            "loss_assumed": "kabul edilen batık kredilerde LGD × funded_amnt (LGD eğitimden)",
            "loss_realized": "kabul edilen batık kredilerde funded − total_rec_prncp − recoveries + collection_recovery_fee",
            "avoided_loss": "reddedilen batık kredilerin kaybı (varsayımla / gerçekleşen)",
            "foregone_income": "reddedilen sağlam kredilerin faiz geliri",
            "identity": "net(model) − net(tümünü kabul) = kaçınılan kayıp − vazgeçilen gelir",
            "per_1000": "1.000 $ başına: toplam $ × 1000 / kümedeki tüm funded_amnt",
        },
        "setup": {"n_boot": n_boot, "random_state": RANDOM_STATE, "paired": True,
                  "grade_rule": "model red oranında, G'den A'ya, sınır sınıfta orantılı pay; her örneklemde yeniden"},
        "results": results,
        "notes": ["Doğrulama B eşiklerin seçildiği kümedir; B'deki kazanç iyimser yanlıdır.",
                  "Model − kurum notu farkı (varsayımla) T6.1'deki net kâr farkıyla aynı tanımdır.",
                  "Gerçekleşen kayıp yalnızca bilgi içindir; eşik seçimi ve karar kuralı LGD varsayımıyla yapılır."],
        "data": {"test_set_opened": False},
        "outputs": {"policies": "reports/tables/monetary_policies.csv",
                    "figures": ["reports/figures/monetary_impact_A.png", "reports/figures/monetary_impact_B.png"]},
    }
    OUT_JSON.write_text(json.dumps(rep, indent=2, ensure_ascii=False), encoding="utf-8")

    for name, r in results.items():
        print(f"{name}:")
        for k in POLICIES:
            v = r["policies"][k]
            pk = v["per_1000"]
            print(f"  {POLICY_LABELS[k]:13s} red {v['reject_rate']:.4f}  net {pk['net_profit_assumed']:7.2f} $/1000"
                  f"  (gerçekleşen {pk['net_profit_realized']:7.2f})  toplam {v['net_profit_assumed'] / 1e6:8.2f} M$"
                  f"  kaçınılan {pk['avoided_loss_assumed']:.2f}  vazgeçilen {pk['foregone_income']:.2f}")
        for c, s in r["bootstrap_per_1000"].items():
            print(f"  {c:32s} [%95 {s['ci_low']:+.2f}; {s['ci_high']:+.2f}]")
    print(f"Yazıldı: {OUT_JSON.relative_to(PROJECT_ROOT)}")


if __name__ == "__main__":
    ap = argparse.ArgumentParser(description="KrediLens T6.2 parasal etki")
    ap.add_argument("--card", type=Path, default=MODEL_CARD_JSON)
    ap.add_argument("--n-boot", type=int, default=1000)
    a = ap.parse_args()
    main(a.card, a.n_boot)
