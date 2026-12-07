"""T6.1 karşılaştırma protokolü birim testleri (sentetik veriyle; gerçek veri gerekmez)."""
import numpy as np
import pandas as pd
import pytest
from sklearn.metrics import roc_auc_score

from src.evaluation import compare as C
from src.evaluation.profit import net_profit


def synthetic(n=400, seed=42):
    rng = np.random.default_rng(seed)
    z = rng.normal(size=n)
    y = (rng.uniform(size=n) < 1 / (1 + np.exp(-(-1.8 + 1.2 * z)))).astype(int)
    p = 1 / (1 + np.exp(-(-1.8 + 1.0 * z + rng.normal(scale=0.5, size=n))))
    # kurum notu: aynı sinyalin daha gürültülü ve kaba (7 düzey) hâli
    noisy = z + rng.normal(scale=1.2, size=n)
    grade = np.array(list("ABCDEFG"))[np.digitize(noisy, np.quantile(noisy, np.linspace(0, 1, 8)[1:-1]))]
    amount = rng.uniform(1000, 20000, n)
    income = np.where(y == 0, amount * rng.uniform(0.05, 0.3, n), 0.0)
    return y, p, grade, income, amount


def delong_reference(y, s1, s2):
    """Doğrudan tanım (O(m·n)): yapısal bileşenler ve fark varyansı."""
    y = np.asarray(y)
    def comps(s):
        pos, neg = s[y == 1], s[y == 0]
        psi = (pos[:, None] > neg[None, :]) + 0.5 * (pos[:, None] == neg[None, :])
        return psi.mean(), psi.mean(axis=1), psi.mean(axis=0)
    a1, v10_1, v01_1 = comps(np.asarray(s1, float))
    a2, v10_2, v01_2 = comps(np.asarray(s2, float))
    m, n = len(v10_1), len(v01_1)
    s10 = np.cov(np.vstack([v10_1, v10_2]))
    s01 = np.cov(np.vstack([v01_1, v01_2]))
    S = s10 / m + s01 / n
    return a1 - a2, np.sqrt(S[0, 0] + S[1, 1] - 2 * S[0, 1])


def test_delong_matches_reference_and_sklearn():
    y, p, grade, _, _ = synthetic(300)
    rank = C.encode_grade(grade)               # bağlı (7 düzeyli) puan
    d = C.delong_test(y, p, rank)
    assert d["auc_1"] == pytest.approx(roc_auc_score(y, p))
    assert d["auc_2"] == pytest.approx(roc_auc_score(y, rank))
    diff, se = delong_reference(y, p, rank)
    assert d["diff"] == pytest.approx(diff)
    assert d["se"] == pytest.approx(se, rel=1e-9)
    assert d["ci_low"] < d["diff"] < d["ci_high"]


def test_delong_identical_scores():
    y, p, _, _, _ = synthetic(200)
    d = C.delong_test(y, p, p)
    assert d["diff"] == 0 and d["p_two_sided"] == pytest.approx(1.0)


def test_point_comparison_same_reject_rate_and_profit():
    y, p, grade, income, amount = synthetic()
    t = float(np.quantile(p, 0.85))
    pt = C.point_comparison(y, p, grade, income, amount, 0.5, t)
    assert pt["reject_rate"] == pytest.approx(float((p >= t).mean()))
    assert pt["grade"]["reject_rate"] == pytest.approx(pt["reject_rate"])
    assert pt["model"]["net_profit"] == pytest.approx(net_profit(y, p, income, amount, 0.5, t))


def test_paired_bootstrap_reproducible_and_paired():
    y, p, grade, income, amount = synthetic()
    t = float(np.quantile(p, 0.85))
    b1 = C.paired_bootstrap(y, p, grade, income, amount, 0.5, t, n_boot=30)
    b2 = C.paired_bootstrap(y, p, grade, income, amount, 0.5, t, n_boot=30)
    pd.testing.assert_frame_equal(b1, b2)
    assert list(b1.columns) == ["reject_rate", "roc_auc", "ks", "net_profit"]
    # her örneklemde not tarafı modelin o örneklemdeki red oranına eşitlenir; oran örneklemler arasında değişir
    assert b1["reject_rate"].nunique() > 1
    pt = C.point_comparison(y, p, grade, income, amount, 0.5, t)
    s = C.summarize(pt, b1)
    for k in C.METRICS:
        assert s[k]["ci_low"] <= s[k]["ci_high"]
        assert s[k]["n_boot"] == 30


def test_decision_rule():
    summ = {"roc_auc": {"ci_low": 0.01, "ci_high": 0.03}, "net_profit": {"ci_low": 0.5, "ci_high": 2.0}}
    ok = C.decide(summ, {"p_one_sided_greater": 0.001, "ci_low": 0.01, "ci_high": 0.03})
    assert ok["h4_supported"] and ok["bootstrap_and_delong_agree"]
    summ_bad = {"roc_auc": {"ci_low": 0.01, "ci_high": 0.03}, "net_profit": {"ci_low": -0.5, "ci_high": 2.0}}
    assert not C.decide(summ_bad, {"p_one_sided_greater": 0.001, "ci_low": 0.01, "ci_high": 0.03})["h4_supported"]
    disagree = C.decide(summ, {"p_one_sided_greater": 0.2, "ci_low": -0.01, "ci_high": 0.03})
    assert not disagree["bootstrap_and_delong_agree"] and not disagree["h4_supported"]
