"""T7.1 çeyreklik kararlılık birim testleri (sentetik veriyle; gerçek veri gerekmez)."""
import numpy as np
import pandas as pd
import pytest
from sklearn.metrics import roc_auc_score

from src.evaluation import stability as S
from src.evaluation.profit import GROUPS

LOW, HIGH = 0.10, 0.25


def synthetic(n_per_q=300, seed=42):
    rng = np.random.default_rng(seed)
    months = np.repeat(np.arange(1, 13), n_per_q // 3)
    n = len(months)
    issue = pd.to_datetime({"year": np.full(n, 2014), "month": months, "day": np.ones(n, int)})
    z = rng.normal(size=n)
    y = (rng.uniform(size=n) < 1 / (1 + np.exp(-(-1.8 + 1.2 * z)))).astype(int)
    p = 1 / (1 + np.exp(-(-1.8 + 1.0 * z + rng.normal(scale=0.5, size=n))))
    amount = rng.uniform(1000, 20000, n)
    q = S.assign_quarter(issue)
    return pd.DataFrame({"quarter": q, "valid_part": [S.QUARTER_PART[v] for v in q], "y": y, "p": p,
                         "amount": amount, "issue_d": issue})


def test_assign_quarter():
    d = pd.to_datetime(["2014-01-01", "2014-03-01", "2014-04-01", "2014-06-01", "2014-07-01", "2014-09-01",
                        "2014-10-01", "2014-12-01"])
    assert list(S.assign_quarter(d)) == ["Ç1", "Ç1", "Ç2", "Ç2", "Ç3", "Ç3", "Ç4", "Ç4"]
    # A/B eşlemesi CLAUDE.md'deki bölmeyle (A = Ocak–Haziran) aynı
    assert [S.QUARTER_PART[q] for q in S.QUARTERS] == ["A", "A", "B", "B"]


@pytest.mark.parametrize("bad", [["2014-12-01", "2015-01-01"], ["2013-12-01"], ["2014-05-01", None]])
def test_assign_quarter_rejects_outside_2014(bad):
    with pytest.raises(ValueError):
        S.assign_quarter(pd.to_datetime(pd.Series(bad)))


def test_evaluate_quarters_tables():
    df = synthetic()
    qt, gt = S.evaluate_quarters(df, LOW, HIGH, n_boot=50)
    assert list(qt["quarter"]) == S.QUARTERS
    assert len(gt) == 4 * len(GROUPS)
    for _, r in qt.iterrows():
        part = df[df["quarter"] == r["quarter"]]
        assert r["n"] == len(part)
        assert r["roc_auc"] == pytest.approx(roc_auc_score(part["y"], part["p"]))
        assert r["roc_auc_ci_low"] <= r["roc_auc"] <= r["roc_auc_ci_high"]
        assert r["ks_ci_low"] <= r["ks"] <= r["ks_ci_high"]
        assert sum(r[f"share_{g}"] for g in GROUPS) == pytest.approx(1.0)
        # grup kuralı eşiklere göre: p < düşük → Düşük, p ≥ yüksek → Yüksek
        assert r["share_Düşük"] == pytest.approx((part["p"] < LOW).mean())
        assert r["share_Yüksek"] == pytest.approx((part["p"] >= HIGH).mean())
    assert gt.groupby("quarter")["n"].sum().to_dict() == qt.set_index("quarter")["n"].to_dict()


def test_evaluate_quarters_reproducible():
    df = synthetic()
    a, _ = S.evaluate_quarters(df, LOW, HIGH, n_boot=30)
    b, _ = S.evaluate_quarters(df, LOW, HIGH, n_boot=30)
    pd.testing.assert_frame_equal(a, b)


def test_evaluate_quarters_requires_all_quarters():
    df = synthetic()
    with pytest.raises(ValueError):
        S.evaluate_quarters(df[df["quarter"] != "Ç4"], LOW, HIGH, n_boot=10)


def test_spread_and_pooled_check(tmp_path):
    df = synthetic()
    qt, _ = S.evaluate_quarters(df, LOW, HIGH, n_boot=30)
    sp = S.spread(qt)
    assert sp["roc_auc"]["range"] == pytest.approx(qt["roc_auc"].max() - qt["roc_auc"].min())
    # Ç3+Ç4 birleşiminin kendi grup tablosuyla karşılaştırma eşleşir; bozulmuş referans eşleşmez
    b = df[df["valid_part"] == "B"]
    ref = S.group_table(b["y"], b["p"], b["amount"], LOW, HIGH).assign(set="valid_B")
    path = tmp_path / "risk_groups.csv"
    ref.to_csv(path, index=False)
    assert S.pooled_check(df, LOW, HIGH, path)["matches"]
    ref.loc[0, "observed_default_rate"] += 0.01
    ref.to_csv(path, index=False)
    assert not S.pooled_check(df, LOW, HIGH, path)["matches"]
    assert not S.pooled_check(df, LOW, HIGH, tmp_path / "yok.csv")["checked"]
