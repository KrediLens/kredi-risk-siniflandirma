"""T4.2 Optuna arama betiği birim testleri (sentetik veriyle; gerçek veri gerekmez)."""
from pathlib import Path

import numpy as np
import optuna
import pandas as pd
import pytest

from src.models import tune

N_FEAT = 6


def synthetic(n=600, seed=42):
    rng = np.random.default_rng(seed)
    X = pd.DataFrame(rng.normal(size=(n, N_FEAT)), columns=[f"f{i}" for i in range(N_FEAT)])
    logit = -2 + 1.2 * X["f0"] - 0.8 * X["f1"]
    y = pd.Series((rng.uniform(size=n) < 1 / (1 + np.exp(-logit))).astype(int))
    return X, y


def fixed_params(model, weighting="weighted"):
    """Her parametre için aralığın alt ucu."""
    p = {k: lo for k, (_, lo, _, _) in tune.SEARCH_SPACE[model].items()}
    return {**p, "weighting": weighting}


@pytest.mark.parametrize("model", ["xgb", "lgbm"])
def test_suggest_params_in_range(model):
    params, spw = tune.suggest_params(optuna.trial.FixedTrial(fixed_params(model)), model, spw_ratio=7.0)
    assert spw == 7.0
    for k, (_, lo, hi, _) in tune.SEARCH_SPACE[model].items():
        assert lo <= params[k] <= hi
    for k, v in tune.FIXED_PARAMS[model].items():
        assert params[k] == v
    _, spw1 = tune.suggest_params(optuna.trial.FixedTrial(fixed_params(model, "unweighted")), model, 7.0)
    assert spw1 == 1.0


def test_sampled_params_within_bounds():
    """TPE'nin ürettiği değerler de aralıkların içinde kalmalı."""
    study = optuna.create_study(sampler=optuna.samplers.TPESampler(seed=42))
    for _ in range(20):
        t = study.ask()
        params, _ = tune.suggest_params(t, "lgbm", 7.0)
        for k, (kind, lo, hi, _) in tune.SEARCH_SPACE["lgbm"].items():
            assert lo <= params[k] <= hi
            if kind == "int":
                assert isinstance(params[k], int)
        study.tell(t, 0.5)


@pytest.mark.parametrize("model", ["xgb", "lgbm"])
def test_study_runs_and_logs(model, tmp_path: Path):
    X, y = synthetic()
    X_a, y_a = synthetic(n=300, seed=7)
    obj = tune.make_objective(model, X, y, X_a, y_a, spw_ratio=float((y == 0).sum() / (y == 1).sum()),
                              n_jobs=1, max_trees=50)
    study = tune.run_study(model, obj, n_trials=3, timeout=None)

    tab = tune.trials_table(study, model)
    assert len(tab) == 3 and (tab["state"] == "COMPLETE").all()
    assert tab["valid_A_roc_auc"].between(0, 1).all()
    assert (tab["n_trees"] <= 50).all()
    assert set(tune.SEARCH_SPACE[model]).issubset(tab.columns)

    best = tune.best_record(study, model)
    assert best["valid_A_roc_auc"] == tab["valid_A_roc_auc"].max()
    assert best["n_trials_complete"] == 3

    fig = tmp_path / "h.png"
    tune.plot_history(tab, model, fig)
    assert fig.stat().st_size > 0


def test_same_seed_same_trials():
    """random_state=42 / TPE seed=42 ile iki koşu aynı parametreleri önermeli."""
    X, y = synthetic()
    X_a, y_a = synthetic(n=300, seed=7)
    runs = []
    for _ in range(2):
        obj = tune.make_objective("lgbm", X, y, X_a, y_a, 7.0, n_jobs=1, max_trees=30)
        runs.append([t.params for t in tune.run_study("lgbm", obj, n_trials=3, timeout=None).trials])
    assert runs[0] == runs[1]


def test_script_does_not_touch_locked_data():
    src = Path(tune.__file__).read_text(encoding="utf-8")
    for bad in ("data/locked", "locked", "test_2015"):
        assert bad not in src
