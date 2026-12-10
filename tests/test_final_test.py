"""T8.2 son değerlendirme betiği testleri.

Test kümesi hiçbir testte okunmaz: kilit, yapay çerçeveler ve kuru çalıştırma çıktılarıyla denetlenir.
"""
import ast
import inspect
import json
from pathlib import Path

import numpy as np
import pandas as pd
import pytest

from src.evaluation import final_test as FT
from src.reporting import make_figures as MF

DRY = FT.OUT_DRY


# ---------------------------------------------------------------------------
# Açılış kilidi
# ---------------------------------------------------------------------------
@pytest.mark.parametrize("confirm", [None, "", "test kümesini aç", "TEST KUMESINI AC", "TEST KÜMESİNİ AÇ "])
def test_guard_refuses_wrong_confirmation(tmp_path: Path, confirm):
    with pytest.raises(PermissionError):
        FT.guard_open_test(confirm, tmp_path, [])


def test_guard_refuses_when_freeze_does_not_match(tmp_path: Path):
    with pytest.raises(PermissionError, match="freeze --verify"):
        FT.guard_open_test(FT.CONFIRM_TEXT, tmp_path, ["/h2_arms: dondurmada yok"])


def test_guard_allows_only_one_run(tmp_path: Path):
    FT.guard_open_test(FT.CONFIRM_TEXT, tmp_path, [])          # ilk açılış geçer
    (tmp_path / "test_results.json").write_text("{}", encoding="utf-8")
    with pytest.raises(PermissionError, match="bir kez"):
        FT.guard_open_test(FT.CONFIRM_TEXT, tmp_path, [])


def test_run_test_mode_stops_before_reading_without_confirmation(monkeypatch):
    # Kilit, test verisi okunmadan önce devreye girer: test_data çağrılırsa test başarısız olur
    monkeypatch.setattr(FT, "verify", lambda *a, **k: [])
    monkeypatch.setattr(FT, "test_data", lambda *a, **k: pytest.fail("test_data çağrılmamalıydı"))
    monkeypatch.setattr(FT, "load_frozen", lambda *a, **k: pytest.fail("model yüklenmemeliydi"))
    with pytest.raises(PermissionError):
        FT.run("test", confirm=None)


def test_locked_file_referenced_only_in_test_path():
    # Kilitli dosya yalnızca test_data içinde okunur; kuru çalıştırma yolu ona dokunmaz
    tree = ast.parse(inspect.getsource(FT))
    users = {node.name for node in ast.walk(tree) if isinstance(node, ast.FunctionDef)
             and any(isinstance(n, ast.Name) and n.id == "TEST_FILE" for n in ast.walk(node))}
    assert users == {"test_data"}
    assert "locked" not in inspect.getsource(FT.dryrun_data)


# ---------------------------------------------------------------------------
# Açılış öncesi veri denetimleri (yapay çerçeve)
# ---------------------------------------------------------------------------
def _fake_test(n=6, year=2015, start=100):
    return pd.DataFrame({FT.ID_COL: [str(i) for i in range(start, start + n)],
                         FT.DATE_COL: pd.to_datetime([f"{year}-{m:02d}-01" for m in range(1, n + 1)])})


def test_check_test_frame_passes_clean_frame():
    out = FT.check_test_frame(_fake_test(), ["1", "2"], [3, 4], n_expected=6)
    assert out == {"n": 6, "n_expected": 6, "all_year": True, "duplicate_ids": 0, "id_overlap_train_valid": 0}


@pytest.mark.parametrize("case", ["count", "year", "duplicate", "overlap"])
def test_check_test_frame_stops(case):
    df, train, n = _fake_test(), ["1"], 6
    if case == "count":
        n = 7
    elif case == "year":
        df.loc[0, FT.DATE_COL] = pd.Timestamp("2014-12-01")
    elif case == "duplicate":
        df.loc[1, FT.ID_COL] = df.loc[0, FT.ID_COL]
    else:
        train = ["100"]                 # metin id, tam sayı karşılaştırmasıyla yakalanır
    with pytest.raises(RuntimeError, match="denetimi"):
        FT.check_test_frame(df, train, [], n_expected=n)


def test_ids_compared_as_integers():
    # "0100" ile 100 aynı kredi: biçimlendirilmiş metin değil tam sayı karşılaştırılır
    assert FT._as_int_ids(pd.Series(["0100", "7"])).tolist() == [100, 7]


# ---------------------------------------------------------------------------
# Kuru çalıştırma çıktıları (python -m src.evaluation.final_test --dry-run)
# ---------------------------------------------------------------------------
needs_dry = pytest.mark.skipif(not (DRY / "dryrun_results.json").exists(),
                               reason="kuru çalıştırma çıktısı yok")


@needs_dry
def test_dryrun_matches_previous_tasks_and_never_opened_test():
    d = json.loads((DRY / "dryrun_results.json").read_text(encoding="utf-8"))
    assert d["mode"] == "dry-run" and d["test_set_opened"] is False
    c = d["consistency_with_previous_tasks"]
    assert c["all_match"] and max(c["max_abs_diff"].values()) <= FT.TOL
    assert len(c["max_abs_diff"]) == 12
    r = d["hypotheses"]["reported_metrics"]
    assert r["high_recall_ci"][0] <= r["high_recall"] <= r["high_recall_ci"][1]


@needs_dry
def test_dryrun_tables_satisfy_make_figures_contract():
    for name, spec in MF.TABLES.items():
        if spec["valid_only"]:
            continue
        tab = pd.read_csv(DRY / f"{name}.csv")
        missing = set(spec["columns"]) - set(tab.columns)
        assert not missing, f"{name}: {missing}"


@needs_dry
def test_make_figures_test_mode_on_dryrun_reproduces_validation(tmp_path: Path):
    # Test kipindeki betik, kuru çalıştırma tablolarından doğrulama (B) hipotez özetini aynen kurmalı
    valid = MF.run("valid", out_root=tmp_path / "v")
    as_test = MF.run("test", out_root=tmp_path / "t", test_dir=DRY)
    hv = pd.read_csv(tmp_path / "v" / "valid" / "tables" / "t00_hypotheses.csv")
    ht = pd.read_csv(tmp_path / "t" / "test" / "tables" / "t00_hypotheses.csv")
    num = hv.select_dtypes("number").columns
    assert list(hv.columns) == list(ht.columns)
    np.testing.assert_allclose(hv[num].to_numpy(float), ht[num].to_numpy(float), rtol=0, atol=1e-12)
    # hedefi olmayan satırlarda (H8, kalibrasyon) met boştur; boşlar eşit sayılır
    pd.testing.assert_series_equal(hv["met"], ht["met"])
    assert (hv["hypothesis"] == ht["hypothesis"]).all()
    assert valid and as_test
