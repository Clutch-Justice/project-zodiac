"""Amendment 4 library: crib constraint and 36-symbol alphabet (synthetic data only; no Z32 glyphs)."""
import sys
from pathlib import Path

import numpy as np
import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))
from zodiac.lm import LETTERS, LETTERS_DIGITS, NgramLM, brown_letters, letters_digits_only  # noqa: E402
from zodiac.solver import crib_positions, gibbs_anneal_batched_crib  # noqa: E402

TEXT = ("THEQUICKBROWNFOXJUMPSOVERTHELAZYDOGANDTHENRUNSAWAYINTOTHEFORESTWHERETHEOTHERANIMALSLIVE"
        "THEREWERETWELVEINCHESOFSNOWONTHEGROUNDANDTHERADIANSWEREMEASUREDWITHCARE") * 20


def tiny_lm(alphabet=LETTERS, text=TEXT):
    return NgramLM(3, alphabet).fit([text])


def test_crib_positions_rejects_symbol_with_two_letters():
    cc = np.array([0, 1, 2])            # crib "ABC"
    ids = np.array([5, 6, 5, 7, 8, 9])  # window at 0: symbol 5 would be A and C -> inconsistent
    assert crib_positions(ids, cc) == [1, 2, 3]


def test_crib_positions_allows_repeated_symbol_for_repeated_letter():
    cc = np.array([0, 1, 0])            # "ABA": a repeated symbol may stand for the repeated A
    ids = np.array([4, 5, 4])
    assert crib_positions(ids, cc) == [0]


def test_crib_constraint_is_honoured_every_restart():
    lm = tiny_lm()
    rng = np.random.default_rng(0)
    ids = rng.integers(0, 20, 32)
    res = gibbs_anneal_batched_crib(ids, lm, np.random.default_rng(1), 12, 8, 16.0, 0.1, "RADIANS")
    feasible = crib_positions(ids, lm.encode("RADIANS"))
    for r in res:
        assert r.position in feasible
        assert r.plaintext[r.position:r.position + 7] == "RADIANS"
        assert np.isclose(r.score, lm.score_str(r.plaintext))


def test_no_consistent_position_gives_minus_inf():
    lm = tiny_lm()
    ids = np.zeros(10, dtype=np.int64)  # one symbol throughout: INCHES (6 distinct letters) cannot fit anywhere
    res = gibbs_anneal_batched_crib(ids, lm, np.random.default_rng(0), 3, 2, 5.0, 0.1, "INCHES")
    assert all(r.score == float("-inf") and r.position == -1 for r in res)


def test_crib_solver_recovers_enciphered_text():
    lm = tiny_lm()
    pt = "THEREWERETWELVEINCHESOFSNOWONTHE"
    x = lm.encode(pt)
    ids = np.unique(x, return_inverse=True)[1]  # monoalphabetic encipherment, symbols relabelled
    res = gibbs_anneal_batched_crib(ids, lm, np.random.default_rng(3), 30, 60, 16.0, 0.08, "INCHES")
    b = max(res, key=lambda r: r.score)
    assert b.score >= lm.score_str(pt) - 1e-9
    assert b.plaintext == pt and b.position == pt.index("INCHES")


def test_36_symbol_model_encodes_digits_and_normalises():
    text = letters_digits_only("In 1961 there were 12 inches, 3 radians and 40 feet. " * 50)
    lm = NgramLM(3, LETTERS_DIGITS).fit([text])
    assert lm.A == 36
    assert lm.decode(lm.encode("AZ09")) == "AZ09"
    for t in lm.tables:  # each conditional distribution sums to 1 over the 36 next symbols
        p = (10.0 ** t.reshape(-1, 36)).sum(1)
        assert np.allclose(p, 1.0)
    with pytest.raises(ValueError):
        NgramLM(3).encode("A1")  # digits are outside the 26-letter alphabet


def test_36_symbol_model_round_trips_through_save(tmp_path):
    lm = NgramLM(3, LETTERS_DIGITS).fit([letters_digits_only("ROOM 101 AND 7 INCHES " * 30)]).float32_tables()
    f = tmp_path / "m.npz"
    lm.save(f)
    m = NgramLM.load(f)
    assert m.alphabet == LETTERS_DIGITS and m.tables[2].dtype == np.float32
    assert m.score_str("ROOM101") == lm.score_str("ROOM101")


def test_26_letter_save_format_unchanged(tmp_path):
    lm = tiny_lm()
    f = tmp_path / "m.npz"
    lm.save(f)
    assert "alphabet" not in np.load(f).files  # files written before amendment 4 keep their exact layout
    assert NgramLM.load(f).alphabet == LETTERS


def test_brown_letters_keep_digits_flag_default_unchanged(tmp_path):
    import zipfile
    z = tmp_path / "b.zip"
    with zipfile.ZipFile(z, "w") as f:
        f.writestr("brown/ca01", "In/in 1961/cd ,/, 12/cd inches/nns ./.")
    assert brown_letters(z)["ca01"] == "ININCHES"
    assert brown_letters(z, keep_digits=True)["ca01"] == "IN196112INCHES"


def test_clopper_pearson_and_clusters():
    import importlib.util
    import math
    from pathlib import Path
    spec = importlib.util.spec_from_file_location("pi", Path(__file__).parents[1] / "experiments/amend4_power_intervals.py")
    m = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(m)
    lo, hi = m.clopper_pearson(0, 7, 0.95)
    assert lo == 0 and math.isclose(hi, 1 - 0.025 ** (1 / 7), rel_tol=1e-9)
    lo, hi = m.clopper_pearson(5, 10, 0.95)          # textbook values 0.1871, 0.8129
    assert math.isclose(lo, 0.18709, abs_tol=1e-4) and math.isclose(hi, 0.81291, abs_tol=1e-4)
    comp, n = m.clusters([0, 10, 40, 100, 131, 162], 32)
    assert n == 2 and comp[0] == comp[40] and comp[100] == comp[162]   # 40 overlaps [10, 42)
    assert m.clusters([0, 32], 32)[1] == 2                              # touching, not sharing a character
