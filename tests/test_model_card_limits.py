"""T8.2 model kartı sınırlılıkları testleri (geçici kart kopyalarıyla; gerçek kart değişmez)."""
import json
from pathlib import Path

import pandas as pd
import pytest

from src.evaluation import model_card_limits as L
from src.models.preprocessing import PROJECT_ROOT

pytestmark = pytest.mark.skipif(
    any(not (PROJECT_ROOT / rel).exists() for rel in L.SOURCES.values()), reason="ölçüt dosyaları yok")

REQUIRED = {"data_scope", "discrimination", "subgroups", "drift", "lgd_sensitivity", "low_rule", "fairness",
            "input_range", "optimism"}


@pytest.fixture(scope="module")
def items():
    return L.limitations(L.load_sources())


@pytest.fixture
def card_files(tmp_path: Path):
    card = {"model_version": "m_platt", "model_file": "models/artifacts/m_platt.joblib", "model_sha256": "abc",
            "thresholds": {"low": 0.1, "high": 0.3}, "frozen": {"manifest_sha256": "x"}}
    cp = tmp_path / "card.json"
    cp.write_text(json.dumps(card), encoding="utf-8")
    md = tmp_path / "kart.md"
    md.write_text("# kart\n| Alan | Değer |\n|---|---|\n| Test kümesi | Açılmadı |\n\n## 2. Amaç\n"
                  "Düşük / Orta / Yüksek risk grupları T5.3'te belirlenecek eşiklerle\nbu olasılıktan "
                  "türetilecektir.\n", encoding="utf-8")
    return cp, md, card


def test_all_required_topics_and_sources_exist(items):
    assert {it["id"] for it in items} == REQUIRED
    for it in items:
        assert it["text"] and it["title"]
        for src in it["sources"]:
            assert (PROJECT_ROOT / src).exists(), src


def test_numbers_come_from_source_files(items):
    by = {it["id"]: it["text"] for it in items}
    sg = pd.read_csv(PROJECT_ROOT / L.SOURCES["subgroup"])
    weakest = sg.sort_values("roc_auc").iloc[0]
    assert f"{weakest['subgroup']} {L.num(weakest['roc_auc'], 3)}" in by["subgroups"]
    for _, f in sg[~sg["h5_met"]].iterrows():
        assert L.num(f["h5_ratio"], 2) in by["subgroups"]
    lr = pd.read_csv(PROJECT_ROOT / L.SOURCES["low_rule"])
    for _, r in lr[~lr["rule_met"]].iterrows():
        assert L.pct(r["low_default_rate"], 2) in by["low_rule"]
    ts = pd.read_csv(PROJECT_ROOT / L.SOURCES["sensitivity"])
    assert L.num(ts.loc[ts["is_frozen_lgd"], "frozen_threshold"].iloc[0], 4) in by["lgd_sensitivity"]


def test_update_is_idempotent_and_keeps_model_fields(card_files, items):
    cp, md, before = card_files
    for _ in range(2):
        L.update_card_json(cp, items, "2026-12-10")
        L.update_card_md(md, items, "2026-12-10")
    card = json.loads(cp.read_text(encoding="utf-8"))
    for k in ("model_version", "model_file", "model_sha256", "thresholds", "frozen"):
        assert card[k] == before[k]
    assert card["card_version"] == L.CARD_VERSION
    assert [h["version"] for h in card["card_history"]] == list(range(1, L.CARD_VERSION + 1))
    assert card["intended_use"] and card["out_of_scope"] and len(card["limitations"]) == len(REQUIRED)
    text = md.read_text(encoding="utf-8")
    assert text.count(L.MD_START) == 1 and text.count(L.MD_END) == 1
    assert text.count("| Kart sürümü |") == 1
    assert "belirlenecek" not in text and "risk değerlendirmesidir, karar değildir" in text


def test_card_says_assessment_not_decision():
    joined = " ".join(L.INTENDED_USE + L.OUT_OF_SCOPE)
    assert "karar değil" in joined and "36 ay" in joined


@pytest.mark.skipif(not (PROJECT_ROOT / L.TEST_RESULTS).exists(), reason="test kümesi açılmadı")
def test_test_results_enter_card(card_files, items):
    """Test açıldıysa: H3 sonucu ve Düşük grup oranı test dosyasından; kart 'açıldı' der."""
    s = L.load_sources()
    h3 = s["test"]["results"]["hypotheses"]["H3"]
    by = {it["id"]: it for it in items}
    assert L.num(h3["roc_auc"], 4) in by["discrimination"]["text"]
    assert ("karşılanmadı" if not h3["met"] else "karşılandı") in by["discrimination"]["text"]
    assert "henüz açılmadı" not in by["discrimination"]["text"]
    low = s["test"]["groups"].set_index("group").loc["Düşük", "observed_default_rate"]
    assert L.pct(low, 2) in by["low_rule"]["text"]
    assert L.TEST_RESULTS in by["drift"]["sources"]
    cp, md, _ = card_files
    meta = L.test_meta(s)
    L.update_card_json(cp, items, "2026-12-10", meta)
    L.update_card_md(md, items, "2026-12-10", meta)
    card = json.loads(cp.read_text(encoding="utf-8"))
    assert card["test_set_opened"] is True and card["test_results"]["file"] == L.TEST_RESULTS
    text = md.read_text(encoding="utf-8")
    assert "| Test kümesi | Açıldı (" in text and "Açılmadı" not in text
    assert text.count("| Kart sürümü |") == 1
