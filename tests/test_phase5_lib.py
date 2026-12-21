import numpy as np
import pytest

from zodiac import phase5 as P
from zodiac.lm import NgramLM
from zodiac.solver import gibbs_anneal


def test_prereg_hash_and_families():
    pr = P.load_prereg()
    assert set(pr["configurations"]["Z13"]) <= set(P.FAMILY_SPECS)
    assert set(pr["configurations"]["Z32"]) <= set(P.FAMILY_SPECS)


def test_family_transform_periodic():
    ids = np.array([0, 1, 0, 1, 2])
    new, cls = P.family_transform(ids, "periodic_p2")
    # (0,0) (1,1) (0,0) (1,1) (2,0) -> 3 key symbols, classes 0,1,0
    assert list(new) == [0, 1, 0, 1, 2] and list(cls) == [0, 1, 0]
    new, cls = P.family_transform(np.array([0, 0, 0]), "periodic_p3")
    assert list(new) == [0, 1, 2] and list(cls) == [0, 1, 2]
    new, cls = P.family_transform(ids, "homophonic")
    assert cls is None and list(new) == [0, 1, 0, 1, 2]


def _toy_lm():
    lm = NgramLM(order=3)
    lm.fit(["THEQUICKBROWNFOXJUMPSOVERTHELAZYDOG" * 50])
    return lm


def test_injective_solver_respects_classes():
    lm = _toy_lm()
    rng = np.random.default_rng(0)
    ids = np.array([0, 1, 2, 3, 0, 1, 4, 5])
    cls = np.zeros(6, dtype=int)
    for r in gibbs_anneal(ids, lm, rng, 3, 10, 1.0, 0.05, sym_class=cls):
        assert len(set(r.key)) == 6
    cls2 = np.array([0, 0, 0, 1, 1, 1])
    for r in gibbs_anneal(ids, lm, rng, 3, 10, 1.0, 0.05, sym_class=cls2):
        assert len(set(r.key[:3])) == 3 and len(set(r.key[3:])) == 3


def test_unconstrained_solver_unchanged_rng_path():
    lm = _toy_lm()
    ids = np.array([0, 1, 2, 0, 1, 3])
    a = gibbs_anneal(ids, lm, np.random.default_rng(5), 2, 5, 1.0, 0.05)
    b = gibbs_anneal(ids, lm, np.random.default_rng(5), 2, 5, 1.0, 0.05, sym_class=None)
    assert [r.key for r in a] == [r.key for r in b]


def test_encipher_distinct_counts():
    rng = np.random.default_rng(1)
    freq = np.full(26, 1 / 26)
    pt = "ABABCAB"
    assert len(np.unique(P.encipher(pt, "monoalphabetic", rng, freq, (26, 100)))) == 3
    # period 2: classes ABCA? -> positions 0,2,4,6 = A,A,C,B (3 distinct) ; 1,3,5 = B,B,A (2 distinct)
    assert len(np.unique(P.encipher(pt, "periodic_p2", rng, freq, (26, 100)))) == 5
    ct = P.encipher(pt, "homophonic", rng, freq, (26, 26))
    assert len(ct) == 7 and len(np.unique(ct)) == 3  # one homophone per letter when K = 26 and freq uniform


def test_word_coverage():
    w = frozenset({"THE", "CAT", "CATS"})
    assert P.word_coverage("THECATS", w) == 1.0
    assert P.word_coverage("XXTHEXX", w) == pytest.approx(3 / 7)


def test_stats():
    null = np.array([1.0, 2.0, 3.0, 4.0])
    assert P.empirical_p(3.5, null) == pytest.approx(2 / 5)
    assert P.empirical_p(10, null) == pytest.approx(1 / 5)
    # leave-one-out: value 4 among the others (1,2,3) -> (1+0)/(3+1)
    loo = P.loo_p(null, null, exclude_self=True)
    assert loo[-1] == pytest.approx(1 / 4) and loo[0] == pytest.approx(4 / 4)
    ref = {"a": np.array([0.0, 2.0]), "b": np.array([0.0, 4.0])}
    t = P.tmax({"a": np.array([2.0]), "b": np.array([2.0])}, ref)
    assert t[0] == pytest.approx(max((2 - 1) / np.sqrt(2), (2 - 2) / np.sqrt(8)))


def test_batched_solver_consistent():
    from zodiac.solver import FastScorer, gibbs_anneal_batched
    lm = _toy_lm()
    ids = np.array([0, 1, 2, 3, 0, 1, 4, 5, 2])
    sc = FastScorer(lm, len(ids))
    rng = np.random.default_rng(3)
    for cls in [None, np.zeros(6, dtype=int), np.array([0, 0, 0, 1, 1, 1])]:
        res = gibbs_anneal_batched(ids, lm, rng, 4, 15, 1.0, 0.05, sym_class=cls)
        assert len(res) == 4
        for r in res:
            assert abs(sc(np.array(r.key)[ids]) - r.score) < 1e-9
            if cls is not None:
                for c in np.unique(cls):
                    k = [r.key[i] for i in np.flatnonzero(cls == c)]
                    assert len(set(k)) == len(k)
    # search quality is measured on real controls by the solver gate (experiments/phase5_controls.py --mode gate),
    # not here: on a toy model both samplers stall in local optima.


def test_c1m_surjective_matches_length_and_distinct_count():
    """Amendment 3: every C1m replicate has length N and exactly S distinct symbols."""
    import numpy as np
    from zodiac import phase5 as P
    rng = np.random.default_rng(0)
    for seq in (list("ABCDEFGHAABBC"), [str(i) for i in range(29)] + ["0", "1", "2"]):
        ids = P.to_ids(seq)
        N, S = len(ids), int(ids.max()) + 1
        for _ in range(200):
            x = P.make_control(P.C1M, seq, [], rng, {})["ids"]
            assert len(x) == N and len(set(x.tolist())) == S and x.max() == S - 1
