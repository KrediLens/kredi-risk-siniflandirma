"""KrediLens — H7 yanıt süresi ve yük testi.

H7 ölçütü (Hafta 1): web uygulamasında tahmin 1 saniyenin altında döner.
Bu betik çalışan bir API'ye (Docker: PostgreSQL + gerçek model) gerçek HTTP istekleri gönderir ve
süreleri ölçer. Sonuç JSON ve Markdown olarak yazılır; rapor Bölüm 5.10 ve 6 bu dosyalardan alınır.

Aşamalar:
  1. /health: model ve veritabanı durumu; sahte modelle ölçüm yapılmaz (--allow-mock ile zorlanabilir).
  2. Isınma: sonuçlara girmeyen istekler (ilk isteklerdeki bağlantı ve önbellek etkisini dışarıda bırakır).
  3. Tek kullanıcı, kayıtlı (POST /predict): H7 kararı buna göre verilir. Arayüzdeki gerçek akış budur.
  4. Tek kullanıcı, kayıtsız (POST /predict?save=false): simülatörün akışı; veritabanı yazımı yok.
  5. Eş zamanlı kullanıcılar: her düzeyde aynı sayıda kayıtlı istek, düzey kadar iş parçacığından.

Başvurular backend/db/seed_demo.generate ile üretilir (demo verisiyle aynı dağılım, büro alanları dahil).
Her istek için iki süre tutulur:
  - uçtan uca (istemci): isteğin gönderilmesinden yanıtın tamamen okunmasına kadar;
  - sunucu: API'nin X-Process-Time-Ms başlığı (doğrulama, model, gerekçe, veritabanı).

Çalıştırma (depo kökünden; API ayrı bir Compose projesiyle açılır, demo veritabanı kirlenmez):
    API_PORT=8001 WEB_PORT=3001 docker compose -p kredilens-yuk up -d --build db api
    PYTHONPATH=. python scripts/load_test.py --base-url http://127.0.0.1:8001
    docker compose -p kredilens-yuk down -v
"""
from __future__ import annotations

import argparse
import hashlib
import json
import math
import os
import platform
import statistics
import subprocess
import sys
import time
import urllib.error
import urllib.request
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime, timezone
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from backend.db.seed_demo import generate  # noqa: E402

LIMIT_MS = 1000.0  # H7 eşiği
FIXED_NOW = datetime(2026, 12, 1, 12, 0, tzinfo=timezone.utc)  # aynı --seed her çalıştırmada aynı başvuruları verir


# ---------------------------------------------------------------------------
# İstek
# ---------------------------------------------------------------------------
def post(url: str, body: bytes, timeout: float) -> dict:
    req = urllib.request.Request(url, data=body, method="POST", headers={"Content-Type": "application/json"})
    t0 = time.perf_counter()
    try:
        with urllib.request.urlopen(req, timeout=timeout) as r:
            r.read()
            status, server = r.status, r.headers.get("X-Process-Time-Ms")
    except urllib.error.HTTPError as e:
        e.read()
        status, server = e.code, e.headers.get("X-Process-Time-Ms")
    except Exception as e:  # zaman aşımı, bağlantı hatası
        return {"client_ms": (time.perf_counter() - t0) * 1000, "server_ms": None, "status": None,
                "error": type(e).__name__}
    return {"client_ms": (time.perf_counter() - t0) * 1000,
            "server_ms": float(server) if server is not None else None, "status": status, "error": None}


def get_json(url: str, timeout: float) -> dict:
    with urllib.request.urlopen(url, timeout=timeout) as r:
        return json.load(r)


# ---------------------------------------------------------------------------
# Özet
# ---------------------------------------------------------------------------
def percentile(values: list[float], q: float) -> float:
    """Doğrusal aradeğerlemeli yüzdelik (numpy 'linear' ile aynı)."""
    xs = sorted(values)
    if len(xs) == 1:
        return xs[0]
    pos = (len(xs) - 1) * q
    lo, hi = math.floor(pos), math.ceil(pos)
    return xs[lo] + (xs[hi] - xs[lo]) * (pos - lo)


def describe(values: list[float]) -> dict | None:
    if not values:
        return None
    r = lambda x: round(x, 2)  # noqa: E731
    return {
        "n": len(values),
        "mean": r(statistics.fmean(values)),
        "p50": r(percentile(values, 0.50)),
        "p90": r(percentile(values, 0.90)),
        "p95": r(percentile(values, 0.95)),
        "p99": r(percentile(values, 0.99)),
        "max": r(max(values)),
        "share_under_1s": round(sum(v < LIMIT_MS for v in values) / len(values), 4),
    }


def summarize(name: str, results: list[dict], wall_s: float, concurrency: int, saved: bool) -> dict:
    ok = [x for x in results if x["status"] == 200]
    return {
        "phase": name,
        "concurrency": concurrency,
        "saved": saved,
        "requests": len(results),
        "ok": len(ok),
        "errors": len(results) - len(ok),
        "error_kinds": sorted({str(x["status"] or x["error"]) for x in results if x["status"] != 200}),
        "wall_seconds": round(wall_s, 2),
        "throughput_rps": round(len(results) / wall_s, 2) if wall_s > 0 else None,
        "client_ms": describe([x["client_ms"] for x in ok]),
        "server_ms": describe([x["server_ms"] for x in ok if x["server_ms"] is not None]),
    }


def run_phase(url: str, bodies: list[bytes], concurrency: int, timeout: float) -> tuple[list[dict], float]:
    t0 = time.perf_counter()
    if concurrency == 1:
        results = [post(url, b, timeout) for b in bodies]
    else:
        with ThreadPoolExecutor(max_workers=concurrency) as pool:
            results = list(pool.map(lambda b: post(url, b, timeout), bodies))
    return results, time.perf_counter() - t0


# ---------------------------------------------------------------------------
# Ortam bilgisi
# ---------------------------------------------------------------------------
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


def environment(model_path: Path) -> dict:
    return {
        "os": platform.platform(),
        "cpu": platform.processor() or None,
        "cpu_count": os.cpu_count(),
        "client_python": platform.python_version(),
        "docker_server": _cmd(["docker", "version", "--format", "{{.Server.Version}}"]),
        "git_commit": _cmd(["git", "rev-parse", "HEAD"]),
        "model_file": str(model_path.relative_to(ROOT)) if model_path.is_relative_to(ROOT) else str(model_path),
        "model_sha256": _sha256(model_path),
        "note": "İstemci ve sunucu aynı bilgisayarda; ağ gecikmesi yerel döngü kadardır.",
    }


# ---------------------------------------------------------------------------
# Çıktı
# ---------------------------------------------------------------------------
def fmt(x: float | None) -> str:
    return "—" if x is None else f"{x:,.1f}".replace(",", " ").replace(".", ",")


def markdown(report: dict) -> str:
    v = report["verdict"]
    lines = [
        "# H7 — Yanıt süresi ve yük testi",
        "",
        f"Ölçüm: {report['created']} · model `{report['health']['model_version']}`"
        f" (sahte model: {'evet' if report['health']['is_mock_model'] else 'hayır'}) · PostgreSQL · Docker",
        f"Başvurular: `seed_demo.generate` (seed {report['config']['seed']}), {report['config']['bureau_share_pct']} %"
        " büro alanlı.",
        "",
        f"**Karar: {v['result']}.** {v['text']}",
        "",
        "Süreler milisaniye. Uçtan uca: istemcinin ölçtüğü süre. Sunucu: API'nin `X-Process-Time-Ms` başlığı.",
        "",
        "| Aşama | Eş zamanlı | İstek | Hata | İstek/sn | Uçtan uca p50 | p95 | p99 | en çok | Sunucu p50 | Sunucu p95 | < 1 sn |",
        "|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|",
    ]
    for p in report["phases"]:
        c, s = p["client_ms"] or {}, p["server_ms"] or {}
        share = c.get("share_under_1s")
        lines.append(
            f"| {p['phase']} | {p['concurrency']} | {p['requests']} | {p['errors']} | {fmt(p['throughput_rps'])}"
            f" | {fmt(c.get('p50'))} | {fmt(c.get('p95'))} | {fmt(c.get('p99'))} | {fmt(c.get('max'))}"
            f" | {fmt(s.get('p50'))} | {fmt(s.get('p95'))} | {'—' if share is None else f'%{share * 100:.1f}'.replace('.', ',')} |"
        )
    env = report["environment"]
    lines += [
        "",
        f"Ortam: {env['os']}, {env['cpu_count']} mantıksal çekirdek, Docker {env['docker_server'] or '?'};"
        f" istemci Python {env['client_python']}. {env['note']}",
        f"Model dosyası SHA-256: `{env['model_sha256'] or '?'}` · kod: `{(env['git_commit'] or '?')[:12]}`",
        "",
    ]
    return "\n".join(lines)


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--base-url", default="http://127.0.0.1:8001")
    ap.add_argument("--warmup", type=int, default=20)
    ap.add_argument("--sequential", type=int, default=500, help="tek kullanıcı, kayıtlı istek sayısı")
    ap.add_argument("--sequential-nosave", type=int, default=200, help="tek kullanıcı, kayıtsız istek sayısı")
    ap.add_argument("--levels", default="5,10,20", help="eş zamanlı kullanıcı düzeyleri (virgülle)")
    ap.add_argument("--per-level", type=int, default=400, help="her eş zamanlı düzeydeki istek sayısı")
    ap.add_argument("--seed", type=int, default=2026)
    ap.add_argument("--timeout", type=float, default=30.0)
    ap.add_argument("--model-path", default=str(ROOT / "models/artifacts/lgbm_bureau20_platt.joblib"))
    ap.add_argument("--out-dir", default=str(ROOT / "reports/load_test"))
    ap.add_argument("--allow-mock", action="store_true", help="sahte modelle de ölç (yalnızca betiği denemek için)")
    args = ap.parse_args(argv)

    base = args.base_url.rstrip("/")
    health = get_json(f"{base}/health", args.timeout)
    print(f"health: {health}")
    if health.get("database") != "ok":
        print("Veritabanı hazır değil; ölçüm yapılmadı.", file=sys.stderr)
        return 2
    if health.get("is_mock_model") and not args.allow_mock:
        print("API sahte modelle çalışıyor; H7 gerçek modelle ölçülür. (--allow-mock yalnızca deneme için)",
              file=sys.stderr)
        return 2

    levels = [int(x) for x in args.levels.split(",") if x.strip()]
    total = args.warmup + args.sequential + args.sequential_nosave + args.per_level * len(levels)
    apps = [a for a, _ in generate(count=total, days=365, seed=args.seed, now=FIXED_NOW)]
    bodies = [json.dumps(a.model_dump(mode="json", exclude_none=True)).encode() for a in apps]
    bureau_share = sum(a.total_bc_limit is not None for a in apps) / len(apps)

    saved_url, nosave_url = f"{base}/predict", f"{base}/predict?save=false"
    it = iter(bodies)
    take = lambda n: [next(it) for _ in range(n)]  # noqa: E731 — her aşama farklı başvurular alır

    run_phase(nosave_url, take(args.warmup), 1, args.timeout)
    phases = []
    plan = [("Tek kullanıcı, kayıtlı", saved_url, args.sequential, 1, True),
            ("Tek kullanıcı, kayıtsız", nosave_url, args.sequential_nosave, 1, False)]
    plan += [("Eş zamanlı, kayıtlı", saved_url, args.per_level, c, True) for c in levels]
    for name, url, n, conc, saved in plan:
        results, wall = run_phase(url, take(n), conc, args.timeout)
        s = summarize(name, results, wall, conc, saved)
        phases.append(s)
        c = s["client_ms"] or {}
        print(f"{name:<26} c={conc:<3} n={n:<4} hata={s['errors']:<3} {s['throughput_rps']} istek/sn  "
              f"p50={c.get('p50')} p95={c.get('p95')} p99={c.get('p99')} max={c.get('max')} ms")

    main_phase = phases[0]
    p95 = (main_phase["client_ms"] or {}).get("p95")
    passed = main_phase["errors"] == 0 and p95 is not None and p95 < LIMIT_MS
    over = [p["concurrency"] for p in phases[2:] if (p["client_ms"] or {}).get("p95", math.inf) >= LIMIT_MS]
    text = (f"Tek kullanıcıda kayıtlı tahminin uçtan uca p95 süresi {fmt(p95)} ms "
            f"(eşik {LIMIT_MS:.0f} ms), {main_phase['errors']} hata.")
    text += (f" p95, {min(over)} eş zamanlı kullanıcıda 1 sn'yi aşıyor." if over
             else " Denenen bütün eş zamanlı düzeylerde de p95 1 sn'nin altında.")
    report = {
        "task": "H7 yanıt süresi ve yük testi",
        "created": datetime.now(timezone.utc).isoformat(timespec="seconds"),
        "criterion": "Tek kullanıcı, kayıtlı POST /predict: uçtan uca p95 < 1000 ms ve hata yok",
        "verdict": {"result": "sağlandı" if passed else "sağlanmadı", "passed": passed, "p95_ms": p95,
                    "text": text},
        "health": health,
        "config": {**{k: v for k, v in vars(args).items() if k not in {"model_path", "out_dir"}},
                   "levels": levels, "bureau_share_pct": round(bureau_share * 100, 1),
                   "applications_generated": len(apps)},
        "environment": environment(Path(args.model_path)),
        "phases": phases,
    }

    out = Path(args.out_dir)
    out.mkdir(parents=True, exist_ok=True)
    (out / "h7_results.json").write_text(json.dumps(report, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    (out / "h7_summary.md").write_text(markdown(report), encoding="utf-8")
    print(f"\nH7: {report['verdict']['result']} — {text}\nYazıldı: {out / 'h7_results.json'}, {out / 'h7_summary.md'}")
    return 0 if passed else 1


if __name__ == "__main__":
    raise SystemExit(main())
