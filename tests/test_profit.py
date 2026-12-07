"""T5.3 net kâr ve eşik birim testleri (sentetik veriyle; gerçek veri gerekmez)."""
from pathlib import Path

import numpy as np
import pandas as pd
import pytest

from src.data import eval_columns
from src.evaluation import profit as P


def toy():
    # 6 kredi: p artan; y=1 olanlar 3. ve 6. kayıt
    y = np.array([0, 0, 1, 0, 0, 1])
    p = np.array([0.05, 0.10, 0.20, 0.30, 0.40, 0.50])
    amount = np.array([1000.0, 1000, 2000, 1000, 1000, 1000])
    income = np.array([100.0, 150, 0, 200, 250, 0])
    return y, p, amount, income


def test_realized_loss_and_lgd():
    # anapara 1000; 300 anapara geri alındı; 100 tahsilat; 20 masraf → kayıp 620
    loss = P.realized_loss([1000.0], [300.0], [100.0], [20.0])
    assert loss[0] == pytest.approx(620.0)
    y = [1, 1, 0]
    lgd = P.estimate_lgd(y, [1000.0, 3000.0, 5000.0], [300.0, 1500.0, 5000.0], [100.0, 0.0, 0.0],
                         [20.0, 0.0, 0.0])
    # (620 + 1500) / (1000 + 3000); sağlam kredi hesaba girmez
    assert lgd == pytest.approx(2120 / 4000)
    with pytest.raises(ValueError):
        P.estimate_lgd([0, 0], [1.0, 1.0], [1.0, 1.0], [0.0, 0.0], [0.0, 0.0])


def test_net_profit_by_hand():
    y, p, amount, income = toy()
    lgd = 0.5
    total = amount.sum()                       # 7000
    # t = 0.35: kabul edilen ilk 4 kredi → gelir 100+150+200, kayıp 0,5×2000
    expected = 1000 * (450 - 1000) / total
    assert P.net_profit(y, p, income, amount, lgd, 0.35) == pytest.approx(expected)
    # hiç red yok
    all_in = 1000 * (700 - 0.5 * 3000) / total
    assert P.net_profit(y, p, income, amount, lgd, 1.0) == pytest.approx(all_in)


def test_profit_curve_matches_pointwise():
    rng = np.random.default_rng(42)
    n = 500
    p = rng.uniform(0.01, 0.6, n)
    y = (rng.uniform(size=n) < p).astype(int)
    amount = rng.uniform(1000, 20000, n)
    income = np.where(y == 0, amount * rng.uniform(0.05, 0.3, n), 0.0)
    grid = P.threshold_grid(p)
    curve = P.profit_curve(y, p, income, amount, 0.6, grid)
    for t in grid[:: max(1, len(grid) // 25)]:
        row = curve.loc[curve["threshold"] == t].iloc[0]
        assert row["net_profit"] == pytest.approx(P.net_profit(y, p, income, amount, 0.6, t))
        assert row["reject_rate"] == pytest.approx(float((p >= t).mean()))
    assert curve["threshold"].iloc[-1] == 1.0
    assert curve.loc[curve["threshold"] == 1.0, "reject_rate"].iloc[0] == 0.0


def test_select_high_is_curve_max_and_prefers_fewer_rejections():
    curve = pd.DataFrame({"threshold": [0.1, 0.2, 0.3, 1.0], "net_profit": [1.0, 5.0, 5.0, 4.0]})
    assert P.select_high(curve) == 0.3


def test_select_low_rule():
    y = np.array([0] * 20 + [1] + [0] * 4 + [1] * 5)      # ilk 20 sağlam, sonra 1 batık ...
    p = np.linspace(0.01, 0.30, len(y))
    grid = P.threshold_grid(p)
    t = P.select_low(y, p, t_high=0.29, thresholds=grid, max_rate=0.07)
    group = p < t
    assert y[group].mean() < 0.07
    # bir adım büyük eşik kuralı bozar ya da yüksek eşiği aşar
    bigger = grid[grid > t]
    if len(bigger) and bigger[0] <= 0.29:
        assert y[p < bigger[0]].mean() >= 0.07
    # sağlayan eşik yoksa None
    assert P.select_low(np.ones(10, int), np.linspace(0.1, 0.5, 10), 0.5, P.threshold_grid(np.linspace(0.1, 0.5, 10))) is None


def test_assign_groups_matches_backend_rule():
    g = P.assign_groups([0.05, 0.10, 0.15, 0.20, 0.25], low=0.10, high=0.20)
    assert list(g) == ["Düşük", "Orta", "Orta", "Yüksek", "Yüksek"]


def test_group_table_and_h5():
    y, p, amount, _ = toy()
    tab = P.group_table(y, p, amount, low=0.15, high=0.45)
    assert list(tab["group"]) == P.GROUPS
    assert tab["n"].sum() == len(y)
    assert tab["share"].sum() == pytest.approx(1.0)
    h5 = P.h5_check(pd.DataFrame({"group": P.GROUPS, "observed_default_rate": [0.05, 0.1, 0.16]}))
    assert h5["ratio"] == pytest.approx(3.2) and h5["passed"]


def test_grade_reject_weights_same_rate():
    grade = np.array(list("AAAABBBCCDEFG"))          # 13 kredi
    for r in (0.0, 1 / 13, 0.2, 0.5, 1.0):
        w = P.grade_reject_weights(grade, r)
        assert w.mean() == pytest.approx(r)
        assert ((w >= 0) & (w <= 1)).all()
    w = P.grade_reject_weights(grade, 3.5 / 13)       # G, F, E tam; D'nin yarısı
    assert w[grade == "G"].tolist() == [1.0] and w[grade == "E"].tolist() == [1.0]
    assert w[grade == "D"].tolist() == [pytest.approx(0.5)]
    assert (w[np.isin(grade, list("ABC"))] == 0).all()
    with pytest.raises(ValueError):
        P.grade_reject_weights(["A", "Z"], 0.1)


def test_weighted_outcome_matches_hard_threshold():
    y, p, amount, income = toy()
    w = P.model_reject_weights(p, 0.35)
    out = P.weighted_outcome(y, income, amount, 0.5, w)
    assert out["net_profit"] == pytest.approx(P.net_profit(y, p, income, amount, 0.5, 0.35))
    assert out["reject_rate"] == pytest.approx(2 / 6)
    assert out["accepted_default_rate"] == pytest.approx(1 / 4)


def test_grade_cut_points_cumulative():
    cuts = P.grade_cut_points(list("AABCDEFGG"))
    assert cuts[0] == ("red yok", 0.0)
    assert cuts[1] == ("G", pytest.approx(2 / 9))
    assert cuts[-1][0] == "B–G" and cuts[-1][1] == pytest.approx(7 / 9)


def test_eval_columns_never_reads_locked():
    with pytest.raises(ValueError):
        eval_columns.split_path("test")
    for name in ("train", "valid"):
        assert "locked" not in eval_columns.split_path(name).parts
    eval_columns.check_not_model_inputs()
    with pytest.raises(ValueError):
        eval_columns.check_not_model_inputs(["loan_amnt"])


def test_profit_loaders_reject_test_split():
    with pytest.raises(ValueError):
        P.load_monetary("test")


def test_card_md_section_is_replaced_not_duplicated(tmp_path: Path):
    md = tmp_path / "kart.md"
    md.write_text("| Risk eşikleri | **Henüz yok** |\n- Eşikler bu sürümde yoktur; arka uç model kartında eşik "
                  "bulamazsa geçici eşiklerle çalışır.\n", encoding="utf-8")
    grp = [{"group": g, "n": 10, "share": 1 / 3, "observed_default_rate": 0.1, "mean_pred": 0.1,
            "principal_share": 1 / 3} for g in P.GROUPS]
    rep = {"thresholds": {"low": 0.1, "high": 0.3}, "lgd": {"assumption": 0.5, "valid_B": 0.5},
           "groups": {"valid_B": grp}, "generated_on": "2026-12-07",
           "h5_valid_B": {"ratio": 4.0, "required": 3.0, "passed": True},
           "grade_same_reject_valid_B": {"reject_rate": 0.1,
                                         "model": {"net_profit": 1.0, "accepted_default_rate": 0.1},
                                         "grade": {"net_profit": 0.5, "accepted_default_rate": 0.12}},
           "selection": {"net_profit_high": 1.0, "net_profit_no_reject": 0.8, "reject_rate": 0.1}}
    P.update_card_md(md, rep)
    P.update_card_md(md, rep)
    text = md.read_text(encoding="utf-8")
    assert text.count(P.MD_START) == 1 and text.count(P.MD_END) == 1
    assert "Henüz yok" not in text and "Eşikler bu sürümde yoktur" not in text
    assert "0,3000" in text
