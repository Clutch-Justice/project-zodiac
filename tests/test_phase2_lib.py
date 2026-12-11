import math
import sys
from pathlib import Path

import numpy as np
import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))
from zodiac import habits  # noqa: E402
from zodiac.lm import NgramLM, decode, encode, letters_only
from zodiac.solver import FastScorer, gibbs_anneal, symbol_ids
from zodiac.transposition import circular_right_shift, decimation_order, reversal_segments

TRAIN = letters_only(
    "the quick brown fox jumps over the lazy dog and then the dog sleeps in the sun while the fox "
    "runs into the woods there is nothing more to say about the fox or the dog or the sun " * 20)


def test_letters_and_codes():
    assert letters_only("a-b C'd 1") == "ABCD"
    assert decode(encode("HELLO")) == "HELLO"


@pytest.mark.parametrize("order", [1, 2, 3, 4])
def test_lm_conditionals_normalise(order):
    m = NgramLM(order).fit([TRAIN])
    for k, t in enumerate(m.tables, start=1):
        p = np.power(10.0, t).reshape(-1, 26)
        assert np.allclose(p.sum(1), 1.0), k


def test_lm_prefers_seen_text():
    m = NgramLM(3).fit([TRAIN])
    assert m.per_char("THEFOXRUNS") > m.per_char("XQZJVKWQXZ")


def test_lm_score_matches_manual_chain_rule():
    m = NgramLM(3).fit([TRAIN])
    x = encode("THEDOG")
    manual = m.tables[0][x[0]] + m.tables[1][x[0] * 26 + x[1]]
    for i in range(2, len(x)):
        manual += m.tables[2][(x[i - 2] * 26 + x[i - 1]) * 26 + x[i]]
    assert math.isclose(m.score(x), manual)


def test_fast_scorer_matches_lm():
    m = NgramLM(4).fit([TRAIN])
    for s in ["A", "TH", "THE", "THEFOXRUNSINTOTHEWOODS"]:
        fs = FastScorer(m, len(s))
        assert math.isclose(fs(encode(s)), m.score_str(s))
        assert math.isclose(fs.batch(encode(s)[None, :])[0], m.score_str(s))


def test_symbol_ids_first_appearance():
    ids, alpha = symbol_ids(list("BAB+"))
    assert list(ids) == [0, 1, 0, 2] and alpha == ["B", "A", "+"]


def test_gibbs_solver_recovers_text_under_homophonic_key():
    m = NgramLM(3).fit([TRAIN])
    pt = TRAIN[:120]
    rng = np.random.default_rng(0)
    ct = [f"{c}{rng.integers(2)}" for c in pt]  # two homophones per letter
    ids, _ = symbol_ids(ct)
    best = max(gibbs_anneal(ids, m, rng, restarts=4, sweeps=150, t_start=len(pt) * 0.05, t_end=len(pt) * 0.0025),
               key=lambda r: r.score)
    assert best.score >= m.score_str(pt) - 1e-6
    assert np.mean([a == b for a, b in zip(best.plaintext, pt)]) > 0.9


def test_decimation_matches_paper_procedure():
    # paper's procedure: start top-left, move down 1 and right 2 with wrap-around
    N, M = 9, 17
    r = c = 0
    manual = []
    for _ in range(N * M):
        manual.append(r * M + c)
        r, c = (r + 1) % N, (c + 2) % M
    assert decimation_order(N, M, 1, 2) == manual
    assert sorted(decimation_order(N, M)) == list(range(N * M))
    assert decimation_order(1, 17)[:3] == [0, 2, 4]
    assert 4 not in decimation_order(N, M, skip=[4])
    with pytest.raises(ValueError):
        decimation_order(9, 18, 1, 2)


def test_shift_and_reversals():
    assert "".join(circular_right_shift("IERRATENYRNOSRVSH", 3, 17)) == "IERHRATENYRNOSRVS"
    segs = reversal_segments("EFILWILLEB", "LIFEWILLBE")
    assert segs == [(0, 4, True), (4, 8, False), (8, 10, True)]
    with pytest.raises(ValueError):
        reversal_segments("ABC", "XYZ")


def test_habits_basic():
    ct = list("abcabdab")
    pt = list("XYZXYZXY")
    assert habits.conflicts(ct, pt) == {}
    assert habits.homophone_sets(ct, pt)["Z"] == ["c", "d"]
    seqs = habits.letter_sequences(list("abab"), list("XXXX"))
    st = habits.cycle_stats(seqs)["X"]
    assert st["switch_rate"] == 1.0 and st["cycle_matches"] == 2 and st["cycle_max"] == 2
    assert habits.repeat_counts(list("aab"), 2) == [1, 0]
    assert habits.conflicts(list("aa"), list("XY")) == {"a": {"X": 1, "Y": 1}}
    assert math.isclose(habits.spearman([1, 2, 3], [10, 20, 30]), 1.0)
    rng = np.random.default_rng(0)
    r = habits.cycle_null(habits.letter_sequences(list("ab" * 10), list("X" * 20)), rng, 200)
    assert r["switch_rate"] == 1.0 and r["p_switch_ge"] < 0.05


def test_partial_scores_sum_consistently():
    m = NgramLM(4).fit([TRAIN])
    ids, _ = symbol_ids(list("ABCADBEAFC"))
    fs = FastScorer(m, len(ids))
    rng = np.random.default_rng(1)
    key = rng.integers(0, 26, size=ids.max() + 1)
    for s in range(ids.max() + 1):
        aff = fs.affected(ids, s)
        k2 = key.copy()
        k2[s] = (key[s] + 5) % 26
        delta_full = fs(k2[ids]) - fs(key[ids])
        part = fs.partial(np.stack([key[ids], k2[ids]]), aff)
        assert math.isclose(delta_full, part[1] - part[0], abs_tol=1e-9)


def test_random_key_and_encipher():
    from zodiac.blind import encipher, random_homophonic_key
    k = random_homophonic_key([1.0] * 25 + [10.0], 54)
    assert k.sum() == 54 and k.min() >= 1 and k[25] == k.max()
    ct = encipher("ZZA", k, np.random.default_rng(0))
    assert len(ct) == 3 and int(ct[2][1:]) < k[0] and int(ct[0][1:]) >= k[:25].sum()


def test_z340_reconstruction_against_published_files():
    from zodiac.controls import read_grid, z340_reading_order
    d = Path(__file__).resolve().parents[1] / "sources/published/doranchak-zodiac-cipher-key-visualizer"
    if not (d / "z340-pt.txt").exists():
        pytest.skip("published files are git-ignored and not present")
    pw, pr = read_grid(d / "z340-pt.txt"), read_grid(d / "z340-untransposed-pt.txt")
    perm = z340_reading_order(pw, pr, "IERRATENYRNOSRVSH", "RATENYRNOSRVSH", "LIFEIS")["perm"]
    ct = read_grid(d / "z340.txt")
    assert "".join(ct[i] for i in perm) == read_grid(d / "z340-untransposed.txt")
