"""T5.1 yeniden eğitim betiği birim testleri (gerçek veri gerekmez)."""
import json
from pathlib import Path

import pytest

from src.models import train_tuned


def _diff(ci_low, ci_high=None):
    return {"roc_auc": {"diff": (ci_low + (ci_high or ci_low + 0.002)) / 2, "ci_low": ci_low,
                        "ci_high": ci_high if ci_high is not None else ci_low + 0.002}}


def test_choose_main_keeps_current_when_not_significant():
    b = {"lgbm_unweighted": 0.658, "xgb_tuned": 0.659, "lgbm_tuned": 0.6595}
    d = {"xgb_tuned": _diff(-0.001, 0.003), "lgbm_tuned": _diff(-0.0005, 0.003)}
    main, reason = train_tuned.choose_main("lgbm_unweighted", ["xgb_tuned", "lgbm_tuned"], b, d)
    assert main == "lgbm_unweighted" and "kalır" in reason


def test_choose_main_picks_best_significant():
    b = {"lgbm_unweighted": 0.658, "xgb_tuned": 0.661, "lgbm_tuned": 0.660}
    d = {"xgb_tuned": _diff(0.001), "lgbm_tuned": _diff(0.0005)}
    main, _ = train_tuned.choose_main("lgbm_unweighted", ["xgb_tuned", "lgbm_tuned"], b, d)
    assert main == "xgb_tuned"


def test_choose_main_ignores_higher_but_not_significant():
    """Nokta değeri daha yüksek ama anlamsız aday, anlamlı adayı geçemez."""
    b = {"lgbm_unweighted": 0.658, "xgb_tuned": 0.662, "lgbm_tuned": 0.660}
    d = {"xgb_tuned": _diff(-0.001, 0.008), "lgbm_tuned": _diff(0.0005)}
    main, _ = train_tuned.choose_main("lgbm_unweighted", ["xgb_tuned", "lgbm_tuned"], b, d)
    assert main == "lgbm_tuned"


def test_check_reproduced():
    best = {"n_trees": 100, "valid_A_roc_auc": 0.65}
    assert train_tuned.check_reproduced("m", best, 0.65, 100)["ok"]
    with pytest.raises(RuntimeError):
        train_tuned.check_reproduced("m", best, 0.651, 100)
    with pytest.raises(RuntimeError):
        train_tuned.check_reproduced("m", best, 0.65, 101)


def test_load_best(tmp_path: Path):
    rec = {"params": {"learning_rate": 0.1}, "scale_pos_weight": 1.0, "valid_A_roc_auc": 0.6,
           "n_trees": 10, "weighting": "unweighted", "best_trial": 0}
    (tmp_path / "lgbm_best.json").write_text(json.dumps(rec), encoding="utf-8")
    assert train_tuned.load_best("lgbm", tmp_path)["n_trees"] == 10
    with pytest.raises(FileNotFoundError):
        train_tuned.load_best("xgb", tmp_path)
    del rec["n_trees"]
    (tmp_path / "lgbm_best.json").write_text(json.dumps(rec), encoding="utf-8")
    with pytest.raises(KeyError):
        train_tuned.load_best("lgbm", tmp_path)


def test_script_does_not_touch_locked_data():
    src = Path(train_tuned.__file__).read_text(encoding="utf-8")
    for bad in ("data/locked", "locked", "test_2015"):
        assert bad not in src
