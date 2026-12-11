import sys
from pathlib import Path

import numpy as np
import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))
from zodiac import glyphs as G  # noqa: E402


def test_otsu_splits_bimodal():
    rng = np.random.default_rng(0)
    v = np.concatenate([rng.normal(80, 10, 500), rng.normal(225, 8, 5000)]).clip(0, 255)
    t = G.otsu_threshold(v)
    assert 100 < t < 205


def test_components_and_holes():
    m = np.zeros((9, 9), bool)
    m[1:8, 1] = m[1:8, 7] = m[1, 1:8] = m[7, 1:8] = True  # square ring -> 1 component, 1 hole
    m[4, 4] = False
    meas = G.measure(m, np.full(m.shape, 50.0))
    assert meas["n_components"] == 1 and meas["n_holes"] == 1


def test_segment_columns_exact_count_and_failure():
    m = np.zeros((5, 20), bool)
    m[:, 1:3] = m[:, 6:8] = m[:, 9:11] = True  # gaps of 3 and 1
    spans, g = G.segment_columns(m, 3, 5, 1)
    assert len(spans) == 3 and g == 0
    spans, g = G.segment_columns(m, 2, 5, 1)
    assert spans == [(1, 3), (6, 11)] and g == 1
    with pytest.raises(ValueError):
        G.segment_columns(m, 4, 5, 1)


def test_similarity_identity_and_difference():
    a = np.zeros((48, 48), bool); a[10:38, 22:26] = True   # vertical bar
    b = np.zeros((48, 48), bool); b[22:26, 10:38] = True   # horizontal bar
    assert G.similarity(a, a) == 1.0
    assert G.similarity(a, b) < 0.2
    assert G.similarity(a, np.roll(a, 2, 1)) == 1.0


def test_normalise_preserves_aspect():
    m = np.ones((10, 40), bool)
    n = G.normalise(m, 48)
    ys, xs = np.nonzero(n)
    assert xs.max() - xs.min() + 1 == 46 and ys.max() - ys.min() + 1 < 15
