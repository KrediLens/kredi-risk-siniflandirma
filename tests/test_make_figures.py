"""T7.5 final şekil/tablo betiği testleri.

Depodaki gerçek ölçüt dosyalarını (reports/, git'te) okur; çıktılar geçici klasöre yazılır. Veri ya da model gerekmez.
"""
import json
import shutil
from pathlib import Path

import pandas as pd
import pytest
from PIL import Image

from src.reporting import make_figures as MF

N_FIG_VALID, N_FIG_TEST = 9, 7
TEST_TABLES = [n for n, t in MF.TABLES.items() if not t["valid_only"]]


@pytest.fixture(scope="module")
def valid_run(tmp_path_factory):
    out = tmp_path_factory.mktemp("final")
    return MF.run("valid", out_root=out), out / "valid"


def test_valid_outputs_exist_with_dpi(valid_run):
    manifest, out = valid_run
    figs = [o for o in manifest["outputs"] if o["kind"] == "figure"]
    tabs = [o for o in manifest["outputs"] if o["kind"] == "table"]
    assert len(figs) == N_FIG_VALID and manifest["skipped"] == []
    assert len(tabs) == len(MF.TABLES) + 1                         # + t00_hypotheses
    for o in figs:
        p = MF.PROJECT_ROOT / o["file"] if not Path(o["file"]).is_absolute() else Path(o["file"])
        assert p.exists()
        dpi = Image.open(p).info["dpi"]
        assert dpi[0] == pytest.approx(MF.S.DPI, abs=0.5)
    assert (out / "manifest.json").exists()


def test_manifest_source_hashes_match(valid_run):
    manifest, _ = valid_run
    for o in manifest["outputs"]:
        assert o["sources"], o["file"]
        for s in o["sources"]:
            assert MF.sha256(MF.PROJECT_ROOT / s["path"]) == s["sha256"]
    frz = manifest["frozen"]
    assert frz["thresholds"] == {"low": 0.1075, "high": 0.2643}


def test_tables_follow_schema(valid_run):
    _, out = valid_run
    for name, spec in MF.TABLES.items():
        tab = pd.read_csv(out / "tables" / f"{name}.csv")
        assert list(tab.columns) == spec["columns"], name


def test_hypotheses_match_source_files(valid_run):
    _, out = valid_run
    h = pd.read_csv(out / "tables" / "t00_hypotheses.csv")
    r = MF.REPORTS
    bureau = json.loads((r / "bureau_metrics.json").read_text(encoding="utf-8"))
    profit = json.loads((r / "profit_metrics.json").read_text(encoding="utf-8"))
    cmp_ = json.loads((r / "compare_metrics.json").read_text(encoding="utf-8"))["results"]["valid_B"]
    h3 = h[h["hypothesis"] == "H3"].iloc[0]
    assert h3["value"] == pytest.approx(bureau["valid_B_bootstrap_ci"]["lgbm_bureau20"]["roc_auc"]["value"])
    h4 = h[h["hypothesis"] == "H4"]
    assert h4.iloc[0]["value"] == pytest.approx(cmp_["paired_bootstrap"]["roc_auc"]["diff"])
    assert h4.iloc[1]["value"] == pytest.approx(cmp_["paired_bootstrap"]["net_profit"]["diff"])
    assert bool(h4.iloc[0]["met"]) == cmp_["decision_rehearsal"]["h4_supported"]
    h5 = h[h["hypothesis"] == "H5"].iloc[0]
    assert h5["value"] == pytest.approx(profit["h5_valid_B"]["ratio"])


def test_test_mode_lists_all_missing_tables(tmp_path):
    with pytest.raises(FileNotFoundError) as e:
        MF.run("test", out_root=tmp_path / "final", test_dir=tmp_path / "empty")
    msg = str(e.value)
    assert all(n in msg for n in TEST_TABLES)
    assert not any(n in msg for n, t in MF.TABLES.items() if t["valid_only"])
    assert not (tmp_path / "final").exists()                       # doğrulamaya geri dönüp çıktı üretmez


def _fake_test_dir(valid_out: Path, dest: Path) -> Path:
    dest.mkdir(parents=True)
    for n in TEST_TABLES:
        shutil.copy(valid_out / "tables" / f"{n}.csv", dest / f"{n}.csv")
    return dest


def test_test_mode_roundtrip(valid_run, tmp_path):
    _, valid_out = valid_run
    test_dir = _fake_test_dir(valid_out, tmp_path / "test")
    m = MF.run("test", out_root=tmp_path / "final", test_dir=test_dir)
    figs = [o for o in m["outputs"] if o["kind"] == "figure"]
    assert len(figs) == N_FIG_TEST
    assert {s["figure"] for s in m["skipped"]} == {"fig08_threshold_sensitivity", "fig09_psi_features"}
    assert m["set_label"] == "Test 2015"
    for o in m["outputs"]:
        if o["kind"] == "table" and "t00" not in o["file"]:
            assert all("test" in s["path"] for s in o["sources"])  # test kipinde kaynak yalnızca test tabloları


def test_test_mode_schema_mismatch(valid_run, tmp_path):
    _, valid_out = valid_run
    test_dir = _fake_test_dir(valid_out, tmp_path / "test")
    t = pd.read_csv(test_dir / "t06_risk_groups.csv").drop(columns=["mean_pred"])
    t.to_csv(test_dir / "t06_risk_groups.csv", index=False)
    with pytest.raises(ValueError, match="t06_risk_groups"):
        MF.run("test", out_root=tmp_path / "final", test_dir=test_dir)


def test_script_reads_no_model_or_data():
    for mod in ("make_figures.py", "style.py"):
        src = (MF.PROJECT_ROOT / "src" / "reporting" / mod).read_text(encoding="utf-8")
        for banned in ("read_parquet", "joblib", "load_split", "data/locked", "locked/"):
            assert banned not in src, (mod, banned)
