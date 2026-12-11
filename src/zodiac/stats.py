"""Structural statistics on symbol sequences.

All functions take a sequence of hashable symbols (a str, or a list of glyph IDs).
"""
from __future__ import annotations

import math
from collections import Counter
from fractions import Fraction
from typing import Dict, Hashable, List, Sequence, Tuple


def pattern(s: Sequence[Hashable]) -> Tuple[int, ...]:
    """Isomorph pattern: first occurrence order. 'ABCA' -> (0,1,2,0)."""
    seen: Dict[Hashable, int] = {}
    return tuple(seen.setdefault(x, len(seen)) for x in s)


def profile(s: Sequence[Hashable]) -> Tuple[int, ...]:
    """Multiplicity profile, sorted descending. 'AABC' -> (2,1,1)."""
    return tuple(sorted(Counter(s).values(), reverse=True))


def equal_pairs(s: Sequence[Hashable]) -> int:
    """Number of position pairs (i<j) holding the same symbol."""
    return sum(v * (v - 1) // 2 for v in Counter(s).values())


def equality_classes(s: Sequence[Hashable]) -> List[List[int]]:
    """1-based positions of each repeated symbol, in order of first appearance."""
    pos: Dict[Hashable, List[int]] = {}
    for i, x in enumerate(s, 1):
        pos.setdefault(x, []).append(i)
    return [p for p in pos.values() if len(p) > 1]


def index_of_coincidence(s: Sequence[Hashable]) -> float:
    n = len(s)
    return 2 * equal_pairs(s) / (n * (n - 1)) if n > 1 else float("nan")


def entropy_bits(s: Sequence[Hashable]) -> float:
    n = len(s)
    return -sum(v / n * math.log2(v / n) for v in Counter(s).values())


def n_patterns_with_profile(prof: Sequence[int]) -> int:
    """Number of distinct isomorph patterns of length sum(prof) with the given multiplicity profile.

    = n! / prod(c_i!) / prod(m_k!)  where m_k = number of symbols with multiplicity k.
    """
    n = sum(prof)
    arrangements = math.factorial(n)
    for c in prof:
        arrangements //= math.factorial(c)
    for m in Counter(prof).values():
        arrangements //= math.factorial(m)
    return arrangements


def p_profile_uniform(prof: Sequence[int], alphabet: int) -> Fraction:
    """Exact probability that n iid uniform draws from an alphabet of size `alphabet`
    have multiplicity profile `prof`.

    P = (#patterns with profile) * alphabet!/(alphabet-u)! / alphabet**n
    """
    n, u = sum(prof), len(prof)
    if u > alphabet:
        return Fraction(0)
    return Fraction(n_patterns_with_profile(prof) * math.perm(alphabet, u), alphabet ** n)


def p_distinct_uniform(n: int, alphabet: int) -> Dict[int, Fraction]:
    """Exact distribution of the number of distinct symbols in n iid uniform draws.

    P(D=k) = S2(n,k) * alphabet!/(alphabet-k)! / alphabet**n   (S2 = Stirling numbers of 2nd kind)
    """
    s2 = stirling2_row(n)
    return {k: Fraction(s2[k] * math.perm(alphabet, k), alphabet ** n)
            for k in range(1, min(n, alphabet) + 1)}


def stirling2_row(n: int) -> List[int]:
    row = [1] + [0] * n  # S2(0,0)=1
    for i in range(1, n + 1):
        new = [0] * (n + 1)
        for k in range(1, i + 1):
            new[k] = k * row[k] + row[k - 1]
        row = new
    return row


def wilson_ci(k: int, n: int, z: float = 1.959963984540054) -> Tuple[float, float]:
    """Wilson score interval for a binomial proportion (default 95%)."""
    if n == 0:
        return (float("nan"), float("nan"))
    p = k / n
    denom = 1 + z * z / n
    centre = (p + z * z / (2 * n)) / denom
    half = z * math.sqrt(p * (1 - p) / n + z * z / (4 * n * n)) / denom
    lo = 0.0 if k == 0 else max(0.0, centre - half)
    hi = 1.0 if k == n else min(1.0, centre + half)
    return (lo, hi)


def binom_two_sided_z(k: int, n: int, p0: float) -> float:
    """Normal-approximation z for observed k successes in n trials against null p0."""
    if p0 <= 0 or p0 >= 1:
        return float("nan")
    return (k - n * p0) / math.sqrt(n * p0 * (1 - p0))


def two_proportion_z(k1: int, n1: int, k2: int, n2: int) -> float:
    p = (k1 + k2) / (n1 + n2)
    if p in (0, 1):
        return 0.0 if k1 * n2 == k2 * n1 else float("inf")
    se = math.sqrt(p * (1 - p) * (1 / n1 + 1 / n2))
    return (k1 / n1 - k2 / n2) / se


def describe(s: Sequence[Hashable]) -> Dict:
    return {
        "length": len(s),
        "distinct": len(set(s)),
        "profile": list(profile(s)),
        "equal_pairs": equal_pairs(s),
        "equality_classes_1based": equality_classes(s),
        "ic": index_of_coincidence(s),
        "entropy_bits": entropy_bits(s),
        "pattern": list(pattern(s)),
    }
