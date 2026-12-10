"""T6.2 dondurma birim testleri (geçici klasörde sahte dosyalarla; gerçek model/veri gerekmez)."""
import json
from pathlib import Path

import pytest

from src.evaluation import freeze as F


@pytest.fixture
def project(tmp_path: Path):
    (tmp_path / "models" / "artifacts").mkdir(parents=True)
    (tmp_path / "models" / "artifacts" / "m_platt.joblib").write_bytes(b"model")
    (tmp_path / "models" / "artifacts" / "m.joblib").write_bytes(b"base")
    (tmp_path / "models" / "artifacts" / "arm.joblib").write_bytes(b"arm")
    (tmp_path / "src").mkdir()
    (tmp_path / "src" / "a.py").write_bytes(b"x = 1\ny = 2\n")
    (tmp_path / "data" / "locked").mkdir(parents=True)
    (tmp_path / "data" / "locked" / "t.parquet").write_bytes(b"secret")
    (tmp_path / "data" / "d.parquet").write_bytes(b"data")
    card = {"model_version": "m_platt", "model_file": "models/artifacts/m_platt.joblib", "base_model": "m",
            "model_sha256": F.sha256_bytes(tmp_path / "models" / "artifacts" / "m_platt.joblib"),
            "thresholds": {"low": 0.1, "high": 0.3},
            "thresholds_info": {"lgd_assumption": 0.52, "lgd_definition": "anapara", "lgd_source": "train"},
            "versions": {"sklearn": "x"}}
    card_path = tmp_path / "models" / "artifacts" / "model_card.json"
    card_path.write_text(json.dumps(card), encoding="utf-8")
    return tmp_path, card_path


def patch_lists(monkeypatch):
    # snapshot'ın varsayılan listeleri tanım anında bağlandığı için sahte listeleri veren sarmalayıcı
    orig = F.snapshot
    monkeypatch.setattr(F, "snapshot", lambda root, card: orig(root, card, ["src/a.py"], ["data/d.parquet"],
                                                                ["data/locked/t.parquet"],
                                                                {"arm": "models/artifacts/arm.joblib"}))


def test_text_hash_ignores_line_endings(tmp_path: Path):
    a, b = tmp_path / "a.py", tmp_path / "b.py"
    a.write_bytes(b"x = 1\ny = 2\n")
    b.write_bytes(b"x = 1\r\ny = 2\r\n")
    assert F.sha256_text(a) == F.sha256_text(b)
    assert F.sha256_bytes(a) != F.sha256_bytes(b)


def test_stat_only_refuses_non_locked_and_never_needs_content(tmp_path: Path):
    with pytest.raises(ValueError):
        F.stat_only(tmp_path / "x.parquet")
    locked = tmp_path / "locked"
    locked.mkdir()
    f = locked / "t.parquet"
    f.write_bytes(b"12345")
    info = F.stat_only(f)
    assert info == {"exists": True, "size_bytes": 5, "mtime_ns": f.stat().st_mtime_ns}


def test_snapshot_refuses_locked_in_hashed_lists(project):
    root, card_path = project
    card = json.loads(card_path.read_text(encoding="utf-8"))
    with pytest.raises(PermissionError):
        F.snapshot(root, card, code=["src/a.py"], data=["data/locked/t.parquet"], locked=[])


def test_freeze_then_verify_then_detect_change(project, monkeypatch):
    root, card_path = project
    patch_lists(monkeypatch)
    man_path = root / "reports" / "freeze" / "m.json"
    md = root / "kart.md"
    md.write_text("# kart\n", encoding="utf-8")
    F.freeze(card_path, md, man_path, root, None)
    assert F.verify(card_path, man_path, root) == []
    assert md.read_text(encoding="utf-8").count(F.MD_START) == 1
    # CRLF'ye çevrilen kod dosyası yanlış alarm vermez
    (root / "src" / "a.py").write_bytes(b"x = 1\r\ny = 2\r\n")
    assert F.verify(card_path, man_path, root) == []
    # gerçek kod değişikliği, eşik değişikliği ve kilitli dosyanın değişmesi yakalanır
    (root / "src" / "a.py").write_bytes(b"x = 2\n")
    card = json.loads(card_path.read_text(encoding="utf-8"))
    card["thresholds"]["high"] = 0.31
    card_path.write_text(json.dumps(card), encoding="utf-8")
    (root / "data" / "locked" / "t.parquet").write_bytes(b"secret-changed")
    problems = F.verify(card_path, man_path, root)
    assert any("src/a.py" in p for p in problems)
    assert any("thresholds/high" in p for p in problems)
    assert any("locked" in p for p in problems)
    # T8.2: H2 kol dosyasının değişmesi de yakalanır
    (root / "models" / "artifacts" / "arm.joblib").write_bytes(b"arm-retrained")
    assert any("h2_arms/arm" in p for p in F.verify(card_path, man_path, root))


def test_refreeze_requires_reason_and_keeps_history(project, monkeypatch):
    root, card_path = project
    patch_lists(monkeypatch)
    man_path = root / "reports" / "freeze" / "m.json"
    md = root / "kart.md"
    md.write_text("# kart\n", encoding="utf-8")
    F.freeze(card_path, md, man_path, root, None)
    with pytest.raises(RuntimeError):
        F.freeze(card_path, md, man_path, root, None)
    out = F.freeze(card_path, md, man_path, root, "deneme gerekçesi")
    assert out["manifest"]["history"][0]["replaced_because"] == "deneme gerekçesi"
    assert md.read_text(encoding="utf-8").count(F.MD_START) == 1
    assert F.verify(card_path, man_path, root) == []
