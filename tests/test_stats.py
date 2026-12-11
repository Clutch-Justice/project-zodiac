import itertools
import math
import random
import sys
from collections import Counter
from fractions import Fraction
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))
from zodiac import stats as S  # noqa: E402


def test_pattern_and_profile():
    assert S.pattern("ABCA") == (0, 1, 2, 0)
    assert S.pattern([7, 7, 3]) == (0, 0, 1)
    assert S.profile("AABCCC") == (3, 2, 1)
    assert S.equal_pairs("AABCCC") == 1 + 3
    assert S.equality_classes("ABAB C") == [[1, 3], [2, 4]]


def test_ic_and_entropy():
    assert S.index_of_coincidence("AAAA") == 1.0
    assert S.index_of_coincidence("ABCD") == 0.0
    assert math.isclose(S.entropy_bits("ABCD"), 2.0)


@pytest.mark.parametrize("n", [1, 2, 3, 4, 5, 6, 7])
def test_pattern_count_matches_brute_force(n):
    # Enumerate all restricted-growth strings of length n (= all isomorph patterns) and bucket by profile.
    counts = Counter()
    for seq in itertools.product(range(n), repeat=n):
        if S.pattern(seq) == tuple(seq):
            counts[S.profile(seq)] += 1
    assert sum(counts.values()) == sum(S.stirling2_row(n))  # Bell number
    for prof, c in counts.items():
        assert S.n_patterns_with_profile(prof) == c


@pytest.mark.parametrize("n,m", [(3, 3), (4, 3), (5, 4), (4, 6)])
def test_exact_profile_probability_by_enumeration(n, m):
    total = m ** n
    counts = Counter(S.profile(seq) for seq in itertools.product(range(m), repeat=n))
    for prof, c in counts.items():
        assert S.p_profile_uniform(prof, m) == Fraction(c, total)
    assert sum(S.p_profile_uniform(p, m) for p in counts) == 1


@pytest.mark.parametrize("n,m", [(5, 4), (6, 10), (13, 54)])
def test_distinct_distribution_sums_to_one(n, m):
    d = S.p_distinct_uniform(n, m)
    assert sum(d.values()) == 1


def test_distinct_distribution_matches_enumeration():
    n, m = 5, 4
    counts = Counter(len(set(seq)) for seq in itertools.product(range(m), repeat=n))
    d = S.p_distinct_uniform(n, m)
    for k, c in counts.items():
        assert d[k] == Fraction(c, m ** n)


def test_profile_impossible_when_alphabet_too_small():
    assert S.p_profile_uniform((1,) * 29 + (2, 2, 2)[:0], 26) == 0


def test_known_z13_style_count():
    # profile (3,2,2,2,1,1,1,1): 13!/(3!2!2!2!) / (1!3!4!) = 900900
    assert S.n_patterns_with_profile((3, 2, 2, 2, 1, 1, 1, 1)) == 900900


def test_wilson_ci_contains_p_and_is_ordered():
    lo, hi = S.wilson_ci(50, 100)
    assert lo < 0.5 < hi
    lo, hi = S.wilson_ci(0, 1000)
    assert lo == 0.0 and 0 < hi < 0.01


def test_two_proportion_z_symmetric():
    assert S.two_proportion_z(10, 100, 10, 100) == 0
    assert S.two_proportion_z(20, 100, 10, 100) == -S.two_proportion_z(10, 100, 20, 100)


def test_mc_agrees_with_exact_uniform():
    rng = random.Random(1)
    n, m, reps = 6, 8, 40000
    prof = (2, 1, 1, 1, 1)
    hits = sum(S.profile([rng.randrange(m) for _ in range(n)]) == prof for _ in range(reps))
    p = float(S.p_profile_uniform(prof, m))
    assert abs(S.binom_two_sided_z(hits, reps, p)) < 4.5
