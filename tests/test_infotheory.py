import itertools
import math
import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))
from zodiac import infotheory as I  # noqa: E402


def brute_compat(seq, m, family, param=None):
    """Count compatible plaintexts by enumerating all symbol->letter keys (tiny cases only)."""
    syms = sorted(set(seq))
    pts = set()
    if family == "periodic_poly":
        p = param
        slots = sorted({(i % p, s) for i, s in enumerate(seq)})
        for key in itertools.product(range(m), repeat=len(slots)):
            k = dict(zip(slots, key))
            ok = all(len({k[(r, s)] for (r2, s) in slots if r2 == r}) == sum(1 for (r2, _) in slots if r2 == r)
                     for r in range(p))
            if ok:
                pts.add(tuple(k[(i % p, s)] for i, s in enumerate(seq)))
        return len(pts)
    for key in itertools.product(range(m), repeat=len(syms)):
        k = dict(zip(syms, key))
        if family == "monoalphabetic" and len(set(key)) < len(key):
            continue
        if family == "homophonic_k" and max(list(key).count(v) for v in set(key)) > param:
            continue
        pts.add(tuple(k[s] for s in seq))
    return len(pts)


@pytest.mark.parametrize("seq", ["ABAC", "ABCD", "AAB", "ABCBA"])
@pytest.mark.parametrize("fam,param", [("monoalphabetic", None), ("homophonic", None), ("homophonic_k", 2),
                                       ("periodic_poly", 2)])
def test_compat_counts_match_brute_force(seq, fam, param):
    m = 4
    got = I.log2_compat(fam, list(seq), m, param)
    want = brute_compat(list(seq), m, fam, param)
    assert (want == 0 and got == float("-inf")) or math.isclose(got, math.log2(want))


def test_bounded_maps_edge_cases():
    assert I.count_bounded_maps(3, 2, 1) == 0          # 3 symbols, 2 letters, injective impossible
    assert I.count_bounded_maps(3, 3, 1) == 6
    assert I.count_bounded_maps(3, 2, 3) == 8           # unbounded = m^s
    assert I.count_bounded_maps(4, 5, 4) == 5 ** 4


def test_falling_and_factorial():
    assert math.isclose(I.log2_falling(26, 2), math.log2(26 * 25))
    assert I.log2_falling(26, 27) == float("-inf")
    assert math.isclose(I.log2_factorial(5), math.log2(120))


def test_expected_and_unicity():
    # homophonic, uniform letters: E = m^S * 2^(N H) / m^N
    assert math.isclose(I.log2_expected(3 * math.log2(26), 5, 26, 2.0), 3 * math.log2(26) - 5 * (math.log2(26) - 2.0))
    assert math.isclose(I.unicity(88.0, 26, math.log2(26) - 4.0), 22.0)
    assert I.unicity(10.0, 26, math.log2(26)) == float("inf")


def test_coincidence_correction_uniform_is_zero():
    assert math.isclose(I.coincidence_correction([3, 2, 1], [1 / 26] * 26), 0.0, abs_tol=1e-12)
    skew = [0.5, 0.5] + [0.0] * 24
    assert I.coincidence_correction([2], skew) > 0


def test_mixed_entropy():
    assert math.isclose(I.mixed_entropy(2.0, 0.0, 10), 2.0)
    assert math.isclose(I.mixed_entropy(2.0, 1.0, 8), 3.0)
    assert I.mixed_entropy(2.0, 0.5, 10) > 2.0


def test_transposition_keys():
    assert math.isclose(I.log2_transposition_keys("columnar", 13, 3), math.log2(2 + 6))
    assert math.isclose(I.log2_transposition_keys("any", 4), math.log2(24))


def test_conditional_entropies_and_bounds():
    text = "AB" * 500
    c = I.plugin_conditional_entropies(text, 3)
    assert math.isclose(c[0], 1.0, abs_tol=1e-3) and abs(c[1]) < 1e-2 and abs(c[2]) < 1e-2
    assert math.isclose(I.fragment_entropy_lower_bound([4.0, 3.0], 0.5, 4), (4 + 3 + 0.5 * 2) / 4)
    lc, n, m = 30.0, 10, 26
    h = I.crossover_entropy(lc, n, m)
    assert math.isclose(I.log2_expected(lc, n, m, h), 0.0, abs_tol=1e-9)
