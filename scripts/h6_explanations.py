"""KrediLens — H6 açıklanabilirlik ölçümü ve örnek gerekçeler.

H6 ölçütü (Hafta 1): her başvuruda 3 Türkçe gerekçe.
Bu betik dondurulmuş gerçek modeli arka ucun kendi servisiyle (ModelService + Explainer) yükler, çok sayıda
başvuruda tahmin ve gerekçe üretir ve şunları ölçer:
  1. Gerekçe üretilen başvuru payı ve özette (summary) tam 3 cümle olan başvuru payı. H6 kararı buna göre verilir.
  2. Toplamsallık: taban değer + grup katkıları toplamı = sınıflandırıcının ham log-oran çıktısı (TreeSHAP'ın
     yerel doğruluk özelliği). Katkılar 6 basamağa yuvarlandığı için fark her başvuruda 1e-4'ten küçük olmalıdır.
  3. Özetlere en sık giren değişken grupları ve yönleri (riski artırıyor / azaltıyor).
  4. Gerekçe süresi (yalnızca katkı hesaplama + gruplama; tahminden ayrı).
Ayrıca her risk grubundan (Düşük / Orta / Yüksek) bir örnek başvuru, olasılığı o grubun ortancasına en yakın
olan seçilerek, girdileri ve gerekçeleriyle yazılır; bir örnek de kredi raporu alanları boş bir başvurudur.

Veritabanı ve Docker gerekmez. Başvurular backend/db/seed_demo.generate ile üretilir (demo verisiyle aynı dağılım,
büro alanları dahil; H7 ile aynı üreteç). Sayılar gerçek kredi verisinden değil yapay başvurulardan gelir; H6 bir
model başarımı değil, gerekçe servisinin davranışı ölçütüdür.

Çalıştırma (depo kökünden):
    PYTHONPATH=. python scripts/h6_explanations.py
"""
from __future__ import annotations

import argparse
import hashlib
import json
import math
import platform
import statistics
import subprocess
import sys
import time
from collections import Counter
from datetime import datetime, timezone
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from backend.app.config import Settings  # noqa: E402
from backend.app.explain import MISSING_VALUE_TEXTS, TOP_K, _split_pipeline, display_values  # noqa: E402
from backend.app.model_service import ModelService, application_to_frame, risk_group  # noqa: E402
from backend.db.seed_demo import generate  # noqa: E402

FIXED_NOW = datetime(2026, 12, 1, 12, 0, tzinfo=timezone.utc)  # aynı --seed her çalıştırmada aynı başvuruları verir
ADDITIVITY_TOL = 1e-4  # yanıttaki her katkı 6 basamağa yuvarlanır; ~34 grupta yuvarlama birikimi en çok ~2e-5
GROUPS = ("Düşük", "Orta", "Yüksek")
INPUT_ROWS = [  # örneklerde gösterilen girdiler (display_values anahtarı, etiket)
    ("loan_amnt", "Kredi tutarı"), ("annual_inc", "Yıllık gelir"), ("dti", "Borç/gelir oranı"),
    ("fico", "FICO puanı"), ("emp_length", "Çalışma süresi"), ("home_ownership", "Ev sahipliği"),
    ("purpose", "Kredi amacı"), ("credit_age", "Kredi geçmişi"), ("open_acc", "Açık hesap"),
    ("delinq_2yrs", "Son 2 yılda gecikme"), ("revol_util", "Döner kredi kullanımı"),
    ("inq_last_6mths", "Son 6 ayda sorgu"),
]


def raw_margin_fn(model):
    """Sınıflandırıcının ham log-oran çıktısı (kalibratörden önce); toplamsallık denetimi için."""
    pre, clf = _split_pipeline(model)
    if pre is None or type(clf).__name__ != "LGBMClassifier":
        return None
    import pandas as pd

    def fn(X):
        Z = pre.transform(X)
        Z = Z if isinstance(Z, pd.DataFrame) else pd.DataFrame(Z, columns=pre.get_feature_names_out())
        return float(clf.predict(Z, raw_score=True)[0])
    return fn


def percentile(values: list[float], q: float) -> float:
    xs = sorted(values)
    pos = (len(xs) - 1) * q
    lo, hi = math.floor(pos), math.ceil(pos)
    return xs[lo] + (xs[hi] - xs[lo]) * (pos - lo)


def _cmd(args: list[str]) -> str | None:
    try:
        out = subprocess.run(args, capture_output=True, text=True, timeout=20, cwd=ROOT)
        return out.stdout.strip() or None if out.returncode == 0 else None
    except (OSError, subprocess.SubprocessError):
        return None


def _sha256(path: Path) -> str | None:
    if not path.is_file():
        return None
    h = hashlib.sha256()
    with path.open("rb") as f:
        for chunk in iter(lambda: f.read(1 << 20), b""):
            h.update(chunk)
    return h.hexdigest()


def pct(x: float) -> str:
    return f"%{x * 100:.1f}".replace(".", ",")


def num(x: float, nd: int = 1) -> str:
    return f"{x:,.{nd}f}".replace(",", " ").replace(".", ",")


def markdown(r: dict) -> str:
    v, m = r["verdict"], r["metrics"]
    lines = [
        "# H6 — Açıklanabilirlik: her başvuruda 3 Türkçe gerekçe",
        "",
        f"Ölçüm: {r['created']} · model `{r['model']['version']}` (sahte model: "
        f"{'evet' if r['model']['is_mock'] else 'hayır'}) · yöntem `{r['model']['method']}` · birim log-oran",
        f"Başvurular: `seed_demo.generate` (seed {r['config']['seed']}), {r['config']['count']} başvuru, "
        f"{pct(m['bureau_share'])} büro alanlı. Yapay başvurular; sayılar model başarımı değildir.",
        "",
        f"**Karar: {v['result']}.** {v['text']}",
        "",
        "| Ölçüt | Değer |",
        "|---|---:|",
        f"| Gerekçe üretilen başvuru | {m['explained']} / {m['n']} |",
        f"| Özette tam {TOP_K} cümle | {m['summary_exact']} / {m['n']} ({pct(m['summary_exact'] / m['n'])}) |",
        f"| Toplamsallık (taban + katkılar = ham çıktı), en büyük fark | {m['additivity_max_abs_error']:.2e} |",
        f"| Boş alan ilk 3 katkı arasındayken özetten çıkarılan başvuru | {m['apps_with_missing_factor_skipped']} |",
        f"| Gerekçe süresi p50 / p95 (ms) | {num(m['explain_ms']['p50'], 2)} / {num(m['explain_ms']['p95'], 2)} |",
        "",
        "## Özete en sık giren gruplar",
        "",
        "Her başvurunun özetindeki 3 grup sayılır (toplam = 3 × başvuru). Yön: o grubun özette riski artırdığı pay.",
        "",
        "| Grup | Özette | Başvuru payı | Riski artırıyor |",
        "|---|---:|---:|---:|",
    ]
    for g in r["summary_groups"][:12]:
        lines.append(f"| {g['label']} | {g['count']} | {pct(g['share_of_apps'])} | {pct(g['increases_share'])} |")
    lines += ["", "## Örnek başvurular", ""]
    for ex in r["examples"]:
        lines += [
            f"### {ex['title']}",
            "",
            f"Batık olasılığı **{pct(ex['probability'])}** → risk grubu **{ex['risk_group']}** "
            f"(eşikler düşük {num(r['model']['thresholds']['low'], 4)}, yüksek {num(r['model']['thresholds']['high'], 4)}).",
            "",
            "Girdiler: " + "; ".join(f"{lbl} {ex['inputs'][k]}" for k, lbl in INPUT_ROWS)
            + f"; kredi raporu alanları {'dolu' if ex['has_bureau'] else 'boş'}.",
            "",
            "Gerekçe özeti (arayüzde gösterilen):",
            "",
            *[f"{i}. {s}" for i, s in enumerate(ex["summary"], 1)],
            "",
            f"En etkili 5 grup (log-oran katkısı; taban {num(ex['base_value'], 3)}):",
            "",
            "| Grup | Değer | Katkı |",
            "|---|---|---:|",
            *[f"| {f['label']} | {f['value']} | {f['contribution']:+.3f} |".replace(f"{f['contribution']:+.3f}",
                                                                              f"{f['contribution']:+.3f}".replace(".", ","))
              for f in ex["top_factors"]],
            "",
        ]
    lines += [
        f"Model dosyası SHA-256: `{r['environment']['model_sha256'] or '?'}` · kod: "
        f"`{(r['environment']['git_commit'] or '?')[:12]}` · Python {r['environment']['python']}",
        "",
    ]
    return "\n".join(lines)


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--count", type=int, default=1000)
    ap.add_argument("--seed", type=int, default=2026)
    ap.add_argument("--out-dir", default=str(ROOT / "reports/h6"))
    ap.add_argument("--allow-mock", action="store_true", help="sahte modelle de çalış (yalnızca betiği denemek için)")
    args = ap.parse_args(argv)

    settings = Settings()
    if not settings.model_path.exists() and not args.allow_mock:
        print(f"Model dosyası yok: {settings.model_path}. H6 gerçek modelle ölçülür.", file=sys.stderr)
        return 2
    svc = ModelService.from_settings(settings)
    if svc.explainer is None:
        print("Gerekçe servisi kurulamadı.", file=sys.stderr)
        return 2
    margin = raw_margin_fn(svc.predictor)

    apps = generate(count=args.count, days=365, seed=args.seed, now=FIXED_NOW)
    rows = []
    for app, created in apps:
        d = created.date()
        X = application_to_frame(app, d)
        p = float(svc.predictor.predict_proba(X)[0][1])
        t0 = time.perf_counter()
        try:
            ex = svc.explainer.explain(X, app, d)
        except Exception as e:  # noqa: BLE001 — sayılır, ölçüm durmaz
            ex = {"error": type(e).__name__}
        ms = (time.perf_counter() - t0) * 1000
        rows.append({"app": app, "date": d, "p": p, "group": risk_group(p, svc.thresholds), "ex": ex, "ms": ms,
                     "margin": margin(X) if margin else None})

    n = len(rows)
    ok = [r for r in rows if "summary" in r["ex"]]
    exact = [r for r in ok if len(r["ex"]["summary"]) == TOP_K]
    add_err = [abs(r["ex"]["base_value"] + sum(f["contribution"] for f in r["ex"]["factors"]) - r["margin"])
               for r in ok if r["margin"] is not None]
    # Boş alan, katkısına göre ilk 3'e girdiği hâlde özetten çıkarıldı mı (yerine sıradaki bilinen grup geldi)
    skipped_missing = sum(
        any(f["value"] in MISSING_VALUE_TEXTS for f in r["ex"]["factors"][:TOP_K] if f["contribution"] != 0)
        for r in ok)
    ms = [r["ms"] for r in rows]

    counts, inc = Counter(), Counter()
    labels = {}
    for r in ok:
        top = [f for f in r["ex"]["factors"]
               if f["contribution"] != 0 and f["value"] not in MISSING_VALUE_TEXTS][:TOP_K]
        for f in top:
            counts[f["feature"]] += 1
            inc[f["feature"]] += f["direction"] == "increases_risk"
            labels[f["feature"]] = f["label"]
    summary_groups = [{"feature": g, "label": labels[g], "count": c, "share_of_apps": round(c / len(ok), 4),
                       "increases_share": round(inc[g] / c, 4)} for g, c in counts.most_common()]

    def example(r: dict, title: str) -> dict:
        ex = r["ex"]
        return {"title": title, "probability": round(r["p"], 4), "risk_group": r["group"],
                "application_date": r["date"].isoformat(), "has_bureau": r["app"].total_bc_limit is not None,
                "application": r["app"].model_dump(mode="json", exclude_none=True),
                "inputs": display_values(r["app"], r["date"]), "summary": ex["summary"],
                "base_value": ex["base_value"], "top_factors": ex["factors"][:5]}

    examples = []
    for g in GROUPS:
        members = [r for r in exact if r["group"] == g and r["app"].total_bc_limit is not None]
        if members:
            med = statistics.median(r["p"] for r in members)
            pick = min(members, key=lambda r: (abs(r["p"] - med), r["p"]))
            examples.append(example(pick, f"Örnek {len(examples) + 1} — {g} risk"))
    no_bureau = [r for r in exact if r["app"].total_bc_limit is None]
    if no_bureau:
        med = statistics.median(r["p"] for r in no_bureau)
        pick = min(no_bureau, key=lambda r: (abs(r["p"] - med), r["p"]))
        examples.append(example(pick, f"Örnek {len(examples) + 1} — kredi raporu alanları boş ({pick['group']} risk)"))

    passed = len(exact) == n
    max_err = max(add_err) if add_err else None
    text = (f"{n} başvurunun {len(ok)}'inde gerekçe üretildi; {len(exact)}'inde özet tam {TOP_K} Türkçe cümle "
            f"({pct(len(exact) / n)}).")
    if max_err is not None:
        text += (f" Toplamsallık her başvuruda sağlanıyor (en büyük fark {max_err:.1e})." if max_err < ADDITIVITY_TOL
                 else f" Toplamsallık farkı {max_err:.1e}; denetlenmeli.")
    report = {
        "task": "H6 açıklanabilirlik — her başvuruda 3 Türkçe gerekçe",
        "created": datetime.now(timezone.utc).isoformat(timespec="seconds"),
        "criterion": f"Her başvuruda özet (summary) tam {TOP_K} Türkçe gerekçe cümlesi içerir",
        "verdict": {"result": "sağlandı" if passed else "sağlanmadı", "passed": passed, "text": text},
        "model": {"version": svc.version, "is_mock": svc.is_mock, "method": svc.explainer.method,
                  "thresholds": svc.thresholds.as_dict(), "thresholds_provisional": svc.thresholds.provisional},
        "config": {"count": args.count, "seed": args.seed, "fixed_now": FIXED_NOW.isoformat()},
        "metrics": {
            "n": n, "explained": len(ok), "summary_exact": len(exact),
            "summary_length_counts": dict(Counter(len(r["ex"].get("summary", [])) for r in rows)),
            "additivity_max_abs_error": max_err, "additivity_checked": len(add_err),
            "apps_with_missing_factor_skipped": skipped_missing,
            "bureau_share": round(sum(r["app"].total_bc_limit is not None for r in rows) / n, 4),
            "risk_group_counts": dict(Counter(r["group"] for r in rows)),
            "explain_ms": {"p50": round(percentile(ms, 0.5), 3), "p95": round(percentile(ms, 0.95), 3),
                           "max": round(max(ms), 3)},
        },
        "summary_groups": summary_groups,
        "examples": examples,
        "environment": {"os": platform.platform(), "python": platform.python_version(),
                        "git_commit": _cmd(["git", "rev-parse", "HEAD"]),
                        "model_sha256": _sha256(settings.model_path)},
    }

    out = Path(args.out_dir)
    out.mkdir(parents=True, exist_ok=True)
    (out / "h6_results.json").write_text(json.dumps(report, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    (out / "h6_summary.md").write_text(markdown(report), encoding="utf-8")
    print(f"H6: {report['verdict']['result']} — {text}\nYazıldı: {out / 'h6_results.json'}, {out / 'h6_summary.md'}")
    return 0 if passed else 1


if __name__ == "__main__":
    raise SystemExit(main())
