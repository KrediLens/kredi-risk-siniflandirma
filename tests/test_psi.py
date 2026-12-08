"""T7.2 PSI birim testleri (sentetik veriyle; gerçek veri gerekmez)."""
import numpy as np
import pandas as pd
import pytest

from src.evaluation import psi as P


def test_identical_distribution_is_zero():
    x = np.random.default_rng(42).normal(size=5000)
    b = P.fit_bins(x)
    v, tab = P.psi_table(x, x, b)
    assert v == pytest.approx(0.0, abs=1e-12)
    assert tab["ref_share"].sum() == pytest.approx(1.0)
    assert tab["bin"].iloc[-1] == P.MISSING


def test_manual_example():
    # iki kutulu değer kümesi: referans %50/%50, güncel %80/%20
    ref = np.array([0] * 50 + [1] * 50)
    cur = np.array([0] * 80 + [1] * 20)
    b = P.fit_bins(ref)
    assert b["kind"] == "values" and b["values"] == [0.0, 1.0]
    expected = (0.8 - 0.5) * np.log(0.8 / 0.5) + (0.2 - 0.5) * np.log(0.2 / 0.5)
    assert P.psi_table(ref, cur, b)[0] == pytest.approx(expected)


def test_edges_from_reference_only():
    rng = np.random.default_rng(42)
    ref = rng.normal(size=4000)
    b = P.fit_bins(ref)
    assert b["kind"] == "edges" and len(b["edges"]) == 9
    edges_before = list(b["edges"])
    shifted = ref + 1.0
    v, tab = P.psi_table(ref, shifted, b)
    assert b["edges"] == edges_before            # güncel veri sınırları değiştirmez
    assert v > P.WARN
    # referans 10'luk dilimlerde eşit dağılır
    assert np.allclose(tab["ref_share"].iloc[:10], 0.1, atol=0.002)


def test_right_closed_bins():
    b = {"kind": "edges", "edges": [1.0, 2.0]}
    # ≤1 → 0, (1;2] → 1, >2 → 2, eksik → 3
    assert list(P.bin_counts([0.5, 1.0, 1.5, 2.0, 3.0, np.nan], b)) == [2, 2, 1, 1]


def test_missing_and_unseen_values():
    b = P.fit_bins([0, 1, 2, 2, np.nan])
    assert P.bin_labels(b)[-2:] == [P.UNSEEN, P.MISSING]
    counts = P.bin_counts([0, 5, np.nan, np.nan, 2], b)
    assert list(counts) == [1, 0, 1, 1, 2]       # 0, 1, 2, görülmemiş (5), eksik


def test_categorical_unseen_and_missing():
    b = P.fit_bins(pd.Series(["a", "b", "b", None]), categorical=True)
    assert b == {"kind": "categorical", "levels": ["a", "b"]}
    counts = P.bin_counts(pd.Series(["a", "c", None, "b", "b"]), b)
    assert list(counts) == [1, 2, 1, 1]          # a, b, görülmemiş (c), eksik


def test_empty_bin_uses_eps():
    v, contrib = P.psi_from_counts([50, 50, 0], [50, 40, 10])
    r, g = np.array([0.5, 0.5, P.EPS]), np.array([0.5, 0.4, 0.1])
    assert v == pytest.approx(float(((g - r) * np.log(g / r)).sum()))
    assert np.isfinite(v) and (contrib >= 0).all()


def test_observed_psi_ignores_missingness_change():
    # aynı değer dağılımı; yalnızca eksik payı %30 → %0: birincil PSI büyük, gözlenen-değer PSI'ı 0
    rng = np.random.default_rng(42)
    vals = rng.normal(size=7000)
    ref = np.concatenate([vals, np.full(3000, np.nan)])
    b = P.fit_bins(ref)
    assert P.psi_table(ref, vals, b)[0] > 1.0
    assert P.psi_observed(ref, vals, b) == pytest.approx(0.0, abs=1e-12)
    assert np.isnan(P.psi_observed(ref, np.full(5, np.nan), b))


def test_score_and_feature_psi_shapes():
    rng = np.random.default_rng(42)
    q = np.repeat(["Ç1", "Ç2", "Ç3", "Ç4"], 500)
    p = rng.uniform(size=2000)
    sc, bins, binning = P.score_psi(p, q)
    assert list(sc["current"]) == ["Ç2", "Ç3", "Ç4"] and (sc["n_ref"] == 500).all()
    assert binning["kind"] == "edges"
    assert len(bins) == 3 * len(P.bin_labels(binning))
    ref = pd.DataFrame({"x": rng.normal(size=3000), "purpose": rng.choice(["car", "other"], 3000)})
    cur = pd.DataFrame({"x": rng.normal(1, 1, 2000), "purpose": rng.choice(["car", "other", "new"], 2000)})
    ft, bnd = P.feature_psi(ref, cur, q, categorical=["purpose"])
    assert set(ft["feature"]) == {"x", "purpose"} and bnd["purpose"]["kind"] == "categorical"
    row = ft.set_index("feature").loc["x"]
    assert row["warn_2014"] and row["psi_quarter_max"] >= max(row[f"psi_{k}"] for k in ["Ç1", "Ç2", "Ç3", "Ç4"])
