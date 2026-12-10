"""T8.3 final raporu yer tutucuları testleri."""
import json
import re
from pathlib import Path

import pandas as pd
import pytest

from src.models.preprocessing import PROJECT_ROOT
from src.reporting import make_figures as MF
from src.reporting import placeholders as P

DOCS = [PROJECT_ROOT / "docs" / "final_rapor_iskelet.md", PROJECT_ROOT / "docs" / "final_rapor_yontem_taslak.md"]
KALIP = PROJECT_ROOT / "docs" / "final_rapor_sonuclar_kalip.md"
RENDERED = PROJECT_ROOT / "docs" / "final_rapor_sonuclar.md"
DRY_DIR, DRY_NAME = P.SOURCES["dryrun"]
TEST_DIR, TEST_NAME = P.SOURCES["test"]
# Provada tanımsız tek değer: skor PSI'ının referansı Ç1 olduğu için doğrulamada Ç1 PSI'ı yoktur (T9.3'te eklendi)
DRY_UNDEFINED = "t07_quarters[quarter=Ç1].score_psi"


# ---------------------------------------------------------------------------
# Biçimlendirme
# ---------------------------------------------------------------------------
@pytest.mark.parametrize("value,spec,out", [
    (0.68082, "4", "0,6808"), (0.0227, "+4", "+0,0227"), (-0.4961, "+2", "−0,50"), (0.0745, "%1", "%7,4"),
    (-0.0044, "pp1", "−0,4 puan"), (0.0030, "pp1", "+0,3 puan"), (283026, "int", "283.026"),
    (2.197e-24, "sci", "2,2 × 10⁻²⁴"), (True, "karar", "sağlandı"), (False, "karar", "sağlanmadı"),
    (True, "destek", "desteklendi"), ("False", "destek", "desteklenmedi"), ("Test 2015", "ham", "Test 2015"),
])
def test_fmt(value, spec, out):
    assert P.fmt(value, spec) == out


@pytest.mark.parametrize("value,spec", [(float("nan"), "4"), (0.5, "karar"), (1.0, "x3")])
def test_fmt_rejects(value, spec):
    with pytest.raises(ValueError):
        P.fmt(value, spec)


# ---------------------------------------------------------------------------
# Çözümleme (yapay klasör)
# ---------------------------------------------------------------------------
@pytest.fixture
def folder(tmp_path: Path):
    pd.DataFrame({"comparison": ["a", "a", "b"], "lgd_basis": ["x", "y", "x"], "v": [1.0, 2.0, 3.0]}).to_csv(
        tmp_path / "t10_diffs.csv", index=False)
    pd.DataFrame({"ece": [0.005]}).to_csv(tmp_path / "t02_cal.csv", index=False)
    (tmp_path / "r.json").write_text(json.dumps({"h": {"ok": True, "ci": [0.1, 0.2]}}), encoding="utf-8")
    return P.Resolver(tmp_path, "r.json")


def test_resolver_selectors(folder):
    assert folder.value("t10_diffs[comparison=a,lgd_basis=y].v") == 2.0
    assert folder.value("t10_diffs[comparison=b].v") == 3.0
    assert folder.value("t02_cal.ece") == 0.005
    assert folder.value("results.h.ok") is True
    assert folder.value("results.h.ci.1") == 0.2


@pytest.mark.parametrize("expr", [
    "t10_diffs[comparison=a].v",          # iki satır: belirsiz
    "t10_diffs.v",                         # çok satırlı tablo, seçici yok
    "t10_diffs[comparison=z].v",           # satır yok
    "t10_diffs[nope=a].v",                 # seçici sütun yok
    "t10_diffs[comparison=b].w",           # sütun yok
    "t99_missing.v",                       # tablo yok
    "results.h.none",                      # anahtar yok
    "results.h.ci",                        # yaprak değil
])
def test_resolver_errors(folder, expr):
    with pytest.raises((KeyError, IndexError)):
        folder.value(expr)


def test_render_fills_and_refuses_partial(folder):
    assert P.render("ECE {{t02_cal.ece|4}}, {{results.h.ok|karar}}", folder) == "ECE 0,0050, sağlandı"
    with pytest.raises(KeyError):
        P.render("{{t02_cal.ece|4}} {{results.h.none|4}}", folder)


# ---------------------------------------------------------------------------
# Rapor belgeleri
# ---------------------------------------------------------------------------
needs_dry = pytest.mark.skipif(not (DRY_DIR / DRY_NAME).exists(), reason="kuru çalıştırma çıktısı yok")


needs_test = pytest.mark.skipif(not (TEST_DIR / TEST_NAME).exists(), reason="test kümesi açılmadı")


@needs_dry
def test_every_placeholder_resolves_in_dryrun():
    problems = P.check(DOCS, P.Sources(P.Resolver(DRY_DIR, DRY_NAME)))
    assert all(DRY_UNDEFINED in p for p in problems), problems
    assert len(P.find(DOCS[0].read_text(encoding="utf-8"))) >= 90


@needs_dry
@needs_test
def test_every_placeholder_resolves_in_test():
    assert P.check([*DOCS, KALIP], P.Sources(P.Resolver(TEST_DIR, TEST_NAME))) == []


@needs_dry
@needs_test
def test_rendered_results_match_template():
    # docs/final_rapor_sonuclar.md elle düzenlenmez: kalıbın test çıktısıyla doldurulmuş hâliyle birebir aynı
    res = P.Sources(P.Resolver(TEST_DIR, TEST_NAME))
    assert RENDERED.read_text(encoding="utf-8") == P.render(KALIP.read_text(encoding="utf-8"), res)


def test_placeholder_tables_exist_in_test_mode():
    # Kullanılan her tablo, final_test.py'nin test kipinde yazdığı tablolardan biri olmalı
    test_tables = {n for n, t in MF.TABLES.items() if not t["valid_only"]}
    for doc in [*DOCS, KALIP]:
        for expr, spec in P.find(doc.read_text(encoding="utf-8")):
            assert P.valid_spec(spec), (doc.name, expr, spec)
            expr = expr.removeprefix(P.Sources.PREFIX)
            if not expr.startswith("results."):
                m = P.ROW_EXPR.match(expr)
                assert m, expr
                # sütunlar final_test.py çıktısında denetlenir (test_every_placeholder_resolves_in_dryrun)
                assert m.group(1) in test_tables, expr


def test_results_template_has_no_hand_written_results():
    # Sonuçlar kalıbında, yer tutucular çıkarıldıktan sonra ondalıklı sonuç sayısı kalmamalı
    text = DOCS[0].read_text(encoding="utf-8")
    part = text.split("## 3. Sonuçlar bölümünün kalıbı", 1)[1].split("## 4. Şekil ve tablo listesi", 1)[0]
    bare = P.PATTERN.sub("", part)
    allowed = {"0,70", "0,05"}                      # hedef ve anlamlılık düzeyi (önceden yazılmış kurallar)
    found = set(re.findall(r"\d+,\d+", bare)) - allowed
    assert not found, found


def test_results_kalip_has_no_hand_written_results():
    # Sonuçlar ve tartışma kalıbında da (açıklama başlığı dışında) elle yazılmış ondalıklı sayı olmamalı
    text = re.sub(r"<!--.*?-->", "", KALIP.read_text(encoding="utf-8"), flags=re.S)
    bare = P.PATTERN.sub("", text)
    allowed = {"0,70", "0,05", "0,10"}              # H3 hedefi, anlamlılık düzeyi, PSI uyarı sınırı (önceden yazılmış)
    found = set(re.findall(r"\d+,\d+", bare)) - allowed
    assert not found, found
