"""KrediLens — T6.2 model ve eşikleri dondurma (test açılışından önce).

Dondurma manifestosu (reports/freeze/freeze_manifest.json, git'e girer) şunları kaydeder:
  - model dosyası ve temel model dosyasının SHA-256'sı, eşikler, LGD varsayımı, kütüphane sürümleri;
  - değerlendirme protokolünün kod dosyalarının SHA-256'sı (satır sonları LF'ye normalleştirilerek: Windows'ta Git'in
    LF↔CRLF çevirisi yanlış alarm üretmesin);
  - eğitim/doğrulama ve değerlendirme veri dosyalarının SHA-256'sı;
  - kilitli test dosyasının YALNIZCA dosya sistemi bilgisi (boyut, değişiklik zamanı). Dosya açılmaz ve okunmaz;
    açılışta aynı bilgi karşılaştırılarak dosyanın dondurmadan sonra değişmediği denetlenir.
Manifestonun SHA-256'sı model kartına (models/artifacts/model_card.json, `frozen`) ve docs/model_karti.md'ye yazılır.

Kurallar:
  - Manifesto varken yeniden dondurmak için --refreeze "<gerekçe>" gerekir; eski kayıt `history` altında korunur.
  - Test açılışından (T8.1) hemen önce `--verify` çalıştırılır; tek bir uyuşmazlık bile açılışı durdurur
    (docs/test_acilis_plani.md).

Kullanım:
    python -m src.evaluation.freeze                      # ilk dondurma
    python -m src.evaluation.freeze --verify             # denetim (çıkış kodu 0 = uyuşuyor)
    python -m src.evaluation.freeze --refreeze "neden"   # gerekçeli yeniden dondurma
"""
from __future__ import annotations

import argparse
import hashlib
import json
import os
import sys
from datetime import datetime
from pathlib import Path

from src.models.calibrate import MODEL_CARD_JSON, MODEL_CARD_MD
from src.models.preprocessing import PROJECT_ROOT

MANIFEST = PROJECT_ROOT / "reports" / "freeze" / "freeze_manifest.json"
TAG_SUGGESTION = "model-v1-frozen"
MD_START, MD_END = "<!-- T6.2 başlangıç -->", "<!-- T6.2 bitiş -->"

# Testteki değerlendirmeyi belirleyen kod (değişirse yeniden dondurma gerekir)
FROZEN_CODE = [
    "src/data/leakage.py", "src/data/prepare_data.py", "src/data/eval_columns.py",
    "src/models/preprocessing.py",
    "src/evaluation/metrics.py", "src/evaluation/grade_benchmark.py",
    "src/evaluation/profit.py", "src/evaluation/compare.py", "src/evaluation/monetary.py",
    "src/evaluation/freeze.py",
    # T8.2: son değerlendirme betiği ve kullandığı çeyrek/PSI fonksiyonları
    "src/evaluation/final_test.py", "src/evaluation/stability.py", "src/evaluation/psi.py",
]
# T8.2 karar (a): H2 tablosundaki karşılaştırma kolları mevcut dosyalarıyla (yeniden eğitim yok)
H2_ARMS = {
    "lr": "models/artifacts/baseline_logreg.joblib",            # 13 girdi, T3.2
    "lgbm_unweighted": "models/artifacts/lgbm_unweighted.joblib",  # 13 girdi, T4.1
}
FROZEN_DATA = [
    "data/processed/train_2007_2013.parquet", "data/processed/valid_2014.parquet",
    "data/benchmark/grade_benchmark.parquet",
    "data/benchmark/monetary_train.parquet", "data/benchmark/monetary_valid.parquet",
]
LOCKED_STAT_ONLY = ["data/locked/test_2015.parquet"]   # açılmaz; yalnızca os.stat


# ---------------------------------------------------------------------------
# Özetler
# ---------------------------------------------------------------------------
def sha256_bytes(path: Path) -> str:
    h = hashlib.sha256()
    with open(path, "rb") as f:
        for chunk in iter(lambda: f.read(1 << 20), b""):
            h.update(chunk)
    return h.hexdigest()


def sha256_text(path: Path) -> str:
    """Metin dosyası: CRLF → LF normalleştirilip özetlenir."""
    return hashlib.sha256(path.read_bytes().replace(b"\r\n", b"\n")).hexdigest()


def stat_only(path: Path) -> dict:
    """Dosyayı açmadan dosya sistemi bilgisi."""
    if "locked" not in path.parts:
        raise ValueError("stat_only yalnızca kilitli dosyalar içindir")
    if not path.exists():
        return {"exists": False}
    st = os.stat(path)
    return {"exists": True, "size_bytes": st.st_size, "mtime_ns": st.st_mtime_ns}


def snapshot(root: Path, card: dict, code=FROZEN_CODE, data=FROZEN_DATA, locked=LOCKED_STAT_ONLY,
             arms=H2_ARMS) -> dict:
    """Dondurulacak her şeyin özeti. Kilitli dosyalar için yalnızca stat_only çağrılır."""
    for rel in data + code:
        if "locked" in Path(rel).parts:
            raise PermissionError(f"Kilitli dosya özetlenemez: {rel}")
    model_file = card["model_file"]
    base_file = f"models/artifacts/{card['base_model']}.joblib"
    return {
        "model": {"version": card["model_version"], "file": model_file,
                  "sha256": sha256_bytes(root / model_file),
                  "base_model_file": base_file, "base_model_sha256": sha256_bytes(root / base_file),
                  "card_model_sha256": card.get("model_sha256")},
        "h2_arms": {k: {"file": f, "sha256": sha256_bytes(root / f)} for k, f in arms.items()},
        "thresholds": card["thresholds"],
        "lgd": {"assumption": card["thresholds_info"]["lgd_assumption"],
                "definition": card["thresholds_info"].get("lgd_definition"),
                "source": card["thresholds_info"].get("lgd_source")},
        "versions": card.get("versions"),
        "code_sha256_lf": {rel: sha256_text(root / rel) for rel in code},
        "data_sha256": {rel: sha256_bytes(root / rel) for rel in data},
        "locked_stat_only": {rel: stat_only(root / rel) for rel in locked},
    }


def compare_snapshots(frozen: dict, now: dict) -> list[str]:
    """Uyuşmazlıkların listesi (boşsa her şey aynı)."""
    problems = []

    def walk(a, b, path):
        if isinstance(a, dict) and isinstance(b, dict):
            for k in sorted(set(a) | set(b)):
                if k not in a:
                    problems.append(f"{path}/{k}: dondurmada yok")
                elif k not in b:
                    problems.append(f"{path}/{k}: şimdi yok")
                else:
                    walk(a[k], b[k], f"{path}/{k}")
        elif a != b:
            problems.append(f"{path}: {a!r} ≠ {b!r}")

    walk(frozen, now, "")
    return problems


def manifest_sha(manifest: dict) -> str:
    return hashlib.sha256(json.dumps(manifest, sort_keys=True, ensure_ascii=False).encode("utf-8")).hexdigest()


# ---------------------------------------------------------------------------
# Kart
# ---------------------------------------------------------------------------
def render_md_section(man: dict, sha: str) -> str:
    s = man["snapshot"]
    th = s["thresholds"]
    hist = f"\n- Yeniden dondurma sayısı: {len(man['history'])} (gerekçeler manifestoda)." if man["history"] else ""
    return f"""{MD_START}
## 9. Dondurma (T6.2)
> Bu bölüm `python -m src.evaluation.freeze` tarafından yazılır. Kaynak: `reports/freeze/freeze_manifest.json`.

| Alan | Değer |
|---|---|
| Dondurma zamanı | {man['frozen_at']} |
| Manifesto SHA-256 | `{sha}` |
| Model dosyası SHA-256 | `{s['model']['sha256']}` |
| Eşikler | düşük {str(th['low']).replace('.', ',')}, yüksek {str(th['high']).replace('.', ',')} |
| LGD varsayımı | {round(s['lgd']['assumption'], 4)} (eğitim; anapara kaybı) |
| Önerilen git etiketi | `{TAG_SUGGESTION}` (manifestoyu içeren commit'e) |

- Manifesto; model, protokol kodu ({len(s['code_sha256_lf'])} dosya) ve veri dosyalarının ({len(s['data_sha256'])})
  özetlerini tutar. Kilitli test dosyası açılmadı; yalnızca boyutu ve değişiklik zamanı kaydedildi.
- Test açılışından önce `python -m src.evaluation.freeze --verify` uyuşmalıdır (docs/test_acilis_plani.md).{hist}
{MD_END}
"""


def update_card(card_path: Path, md_path: Path, man: dict, sha: str) -> None:
    import re
    card = json.loads(card_path.read_text(encoding="utf-8"))
    card["frozen"] = {"frozen_at": man["frozen_at"], "manifest": "reports/freeze/freeze_manifest.json",
                      "manifest_sha256": sha, "tag_suggestion": TAG_SUGGESTION}
    card_path.write_text(json.dumps(card, indent=2, ensure_ascii=False), encoding="utf-8")
    if md_path.exists():
        text = md_path.read_text(encoding="utf-8")
        section = render_md_section(man, sha)
        if MD_START in text and MD_END in text:
            text = re.sub(re.escape(MD_START) + r".*?" + re.escape(MD_END) + r"\n?", lambda _: section, text,
                          flags=re.S)
        else:
            text = text.rstrip("\n") + "\n\n" + section
        md_path.write_text(text, encoding="utf-8")


# ---------------------------------------------------------------------------
# Komutlar
# ---------------------------------------------------------------------------
def load_card(card_path: Path) -> dict:
    card = json.loads(card_path.read_text(encoding="utf-8"))
    if "thresholds" not in card or "lgd_assumption" not in (card.get("thresholds_info") or {}):
        raise RuntimeError("Model kartında eşik/LGD yok; önce `python -m src.evaluation.profit` (T5.3).")
    return card


def freeze(card_path: Path, md_path: Path, manifest_path: Path, root: Path, refreeze_reason: str | None) -> dict:
    card = load_card(card_path)
    snap = snapshot(root, card)
    if snap["model"]["sha256"] != snap["model"]["card_model_sha256"]:
        raise RuntimeError("Model dosyasının SHA-256'sı kartla uyuşmuyor; dondurulamaz.")
    history = []
    if manifest_path.exists():
        old = json.loads(manifest_path.read_text(encoding="utf-8"))
        if not refreeze_reason:
            raise RuntimeError("Manifesto zaten var. Denetim için --verify; yeniden dondurmak için "
                               "--refreeze \"<gerekçe>\" kullanın.")
        history = old.get("history", []) + [{"frozen_at": old["frozen_at"], "manifest_sha256": manifest_sha(old),
                                             "replaced_because": refreeze_reason}]
    man = {"task": "T6.2 Dondurma", "frozen_at": datetime.now().astimezone().isoformat(timespec="seconds"),
           "tag_suggestion": TAG_SUGGESTION, "snapshot": snap, "history": history,
           "test_set_opened": False}
    manifest_path.parent.mkdir(parents=True, exist_ok=True)
    manifest_path.write_text(json.dumps(man, indent=2, ensure_ascii=False), encoding="utf-8")
    sha = manifest_sha(man)
    update_card(card_path, md_path, man, sha)
    return {"manifest_sha256": sha, "manifest": man}


def verify(card_path: Path, manifest_path: Path, root: Path) -> list[str]:
    if not manifest_path.exists():
        return ["manifesto yok; önce dondurun"]
    man = json.loads(manifest_path.read_text(encoding="utf-8"))
    card = load_card(card_path)
    problems = compare_snapshots(man["snapshot"], snapshot(root, card))
    frozen_card = card.get("frozen") or {}
    if frozen_card.get("manifest_sha256") != manifest_sha(man):
        problems.append("model kartındaki manifest_sha256 manifestoyla uyuşmuyor")
    return problems


def main() -> int:
    ap = argparse.ArgumentParser(description="KrediLens T6.2 model ve eşikleri dondurma")
    ap.add_argument("--verify", action="store_true", help="Dondurulmuş hâlle karşılaştır")
    ap.add_argument("--refreeze", metavar="GEREKÇE", default=None, help="Gerekçeli yeniden dondurma")
    ap.add_argument("--card", type=Path, default=MODEL_CARD_JSON)
    a = ap.parse_args()
    if a.verify:
        problems = verify(a.card, MANIFEST, PROJECT_ROOT)
        if problems:
            print("UYUŞMAZLIK — test açılışı yapılamaz:")
            for p in problems:
                print(f"  - {p}")
            return 1
        print("Dondurulmuş hâlle uyuşuyor (model, eşikler, LGD, kod, veri, kilitli dosya bilgisi).")
        return 0
    out = freeze(a.card, MODEL_CARD_MD, MANIFEST, PROJECT_ROOT, a.refreeze)
    s = out["manifest"]["snapshot"]
    print(f"Donduruldu: {MANIFEST.relative_to(PROJECT_ROOT)}")
    print(f"  manifesto SHA-256 {out['manifest_sha256']}")
    print(f"  model {s['model']['version']}  SHA-256 {s['model']['sha256'][:16]}…  eşikler {s['thresholds']}")
    print(f"  kod {len(s['code_sha256_lf'])} dosya, veri {len(s['data_sha256'])} dosya, kilitli: yalnızca stat")
    print(f"Önerilen etiket (manifestoyu içeren commit'ten sonra): git tag -a {TAG_SUGGESTION} -m \"T6.2 dondurma\"")
    return 0


if __name__ == "__main__":
    sys.exit(main())
