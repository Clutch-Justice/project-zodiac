"""Transposition helpers for the Z340 positive control.

Implements the (n, m)-decimation of an N x M grid as defined in Oranchak, Blake & Van Eycke
(arXiv:2403.17350v1, section 5.3): output k = cell (n*k mod N, m*k mod M), k = 0 .. N*M-1,
proper when n is coprime to N and m to M. Cells may be skipped (the paper's "ignored during the
transposition step").
"""
from __future__ import annotations

from math import gcd
from typing import Iterable, List, Sequence, Tuple


def decimation_order(N: int, M: int, n: int = 1, m: int = 2, skip: Iterable[int] = ()) -> List[int]:
    """Row-major cell indices of an N x M grid in decimation reading order, minus `skip`."""
    if gcd(n, N) != 1 or gcd(m, M) != 1:
        raise ValueError("improper decimation: n must be coprime to N and m to M")
    skip = set(skip)
    order = [((n * k) % N) * M + (m * k) % M for k in range(N * M)]
    if len(set(order)) != N * M:  # pragma: no cover - guaranteed by CRT when gcd(N, M) == 1
        raise ValueError("decimation does not visit every cell (N and M not coprime)")
    return [c for c in order if c not in skip]


def circular_right_shift(s: Sequence, start: int, end: int) -> list:
    """Circularly right-shift s[start:end] by one position."""
    s = list(s)
    seg = s[start:end]
    s[start:end] = seg[-1:] + seg[:-1]
    return s


def reversal_segments(raw: str, published: str) -> List[Tuple[int, int, bool]]:
    """Explain `published` as `raw` cut into consecutive segments, each kept or reversed.

    Greedy from the left: at each point take the longest segment that matches either kept or
    reversed (kept preferred on ties). Returns (start, end, reversed) triples, or raises
    ValueError if no such explanation exists.
    """
    if len(raw) != len(published):
        raise ValueError("length mismatch")
    out: List[Tuple[int, int, bool]] = []
    i = 0
    while i < len(raw):
        best = None
        for j in range(len(raw), i, -1):
            if raw[i:j] == published[i:j]:
                best = (i, j, False)
                break
            if raw[i:j][::-1] == published[i:j]:
                best = (i, j, True)
                break
        if best is None:
            raise ValueError(f"no segment explanation at position {i}")
        out.append(best)
        i = best[1]
    return out
