"""Information-theoretic limits (Phase 3).

Two tools:

1. Classical unicity distance (Shannon 1949): U = H(K) / D, where H(K) is the key entropy in bits
   and D = log2(m) - H is the plaintext redundancy in bits per letter (m = plaintext alphabet size,
   H = entropy per letter).

2. Pattern-specific expected number of meaningful decryptions of one given ciphertext, under the
   random-cipher assumption (Shannon 1949; Hellman 1977):
       log2 E = log2 |C| - N * D
   where |C| is the number of plaintext strings of length N compatible with the ciphertext under
   the method family (counted exactly from the ciphertext's equality pattern) and 2^(-N D) is the
   share of all m^N strings that are meaningful. E well above 1: many meaningful readings fit, so a
   unique solution is not expected. E well below 1: a meaningful fit is unlikely to be chance.

   Refinement for letter coincidences: the random-cipher model assumes a repeated symbol forces a
   coincidence of probability 1/m per extra occurrence. In English a class of c equal symbols needs c
   equal letters, probability sum_l p_l^c (independence approximation). `coincidence_correction`
   gives the log2 factor that replaces (1/m)^(c-1) by sum_l p_l^c, class by class.

No candidate plaintext is generated or scored here: everything is arithmetic on N, the equality
pattern, the alphabet size and an entropy figure.
"""
from __future__ import annotations

import math
from math import comb, lgamma, log
from typing import Dict, Iterable, List, Sequence

LN2 = log(2)


def log2_factorial(n: int) -> float:
    return lgamma(n + 1) / LN2


def log2_falling(m: int, s: int) -> float:
    """log2(m! / (m - s)!): injective maps from s symbols into m letters; -inf if s > m."""
    if s > m:
        return float("-inf")
    return log2_factorial(m) - log2_factorial(m - s)


def count_bounded_maps(s: int, m: int, k: int) -> int:
    """Exact number of maps from s labelled symbols to m letters with at most k symbols per letter."""
    dp = [0] * (s + 1)
    dp[0] = 1
    for _ in range(m):
        new = [0] * (s + 1)
        for used, ways in enumerate(dp):
            if not ways:
                continue
            for j in range(0, min(k, s - used) + 1):
                new[used + j] += ways * comb(s - used, j)
        dp = new
    return dp[s]


def log2_int(x: int) -> float:
    if x <= 0:
        return float("-inf")
    # exact for big ints: use bit length to avoid float overflow
    b = x.bit_length()
    if b < 1000:
        return math.log2(x)
    shift = b - 64
    return math.log2(x >> shift) + shift


def classes(seq: Sequence[str]) -> List[int]:
    """Sizes of the equality classes (one per distinct symbol)."""
    c: Dict[str, int] = {}
    for s in seq:
        c[s] = c.get(s, 0) + 1
    return list(c.values())


def log2_compat(family: str, seq: Sequence[str], m: int, param: int | None = None) -> float:
    """log2 of the number of length-N plaintexts over m letters compatible with `seq`.

    families:
      monoalphabetic      distinct symbols -> distinct letters
      homophonic          any symbol -> any letter (several symbols may share a letter)
      homophonic_k        as homophonic, at most `param` symbols per letter
      periodic_poly       `param` independent monoalphabetic alphabets used in rotation
                          (upper bound for Vigenere / Beaufort / Quagmire of that period)
    """
    S = len(set(seq))
    if family == "monoalphabetic":
        return log2_falling(m, S)
    if family == "homophonic":
        return S * math.log2(m)
    if family == "homophonic_k":
        return log2_int(count_bounded_maps(S, m, int(param)))
    if family == "periodic_poly":
        p = int(param)
        total = 0.0
        for r in range(p):
            total += log2_falling(m, len(set(seq[r::p])))
        return total
    raise ValueError(family)


def log2_transposition_keys(kind: str, n: int, max_width: int | None = None) -> float:
    """log2 of the number of transposition keys (upper bound on distinct permutations).

    columnar: keyed columnar transposition, widths 2..max_width (sum of w!).
    any: every permutation of n positions (n!).
    """
    if kind == "columnar":
        return math.log2(sum(math.factorial(w) for w in range(2, max_width + 1)))
    if kind == "any":
        return log2_factorial(n)
    raise ValueError(kind)


def coincidence_correction(class_sizes: Iterable[int], freqs: Sequence[float]) -> float:
    """log2 of prod over classes of (sum_l p_l^c) / (1/m)^(c-1), m = len(freqs)."""
    m = len(freqs)
    out = 0.0
    for c in class_sizes:
        if c > 1:
            out += math.log2(sum(p ** c for p in freqs)) + (c - 1) * math.log2(m)
    return out


def log2_expected(log2_c: float, n: int, m: int, entropy_bits: float) -> float:
    """log2 E = log2|C| - N * (log2 m - H)."""
    return log2_c - n * (math.log2(m) - entropy_bits)


def unicity(key_bits: float, m: int, entropy_bits: float) -> float:
    d = math.log2(m) - entropy_bits
    return float("inf") if d <= 0 else key_bits / d


def mixed_entropy(h_letters: float, frac_other: float, n_other: int) -> float:
    """Entropy per symbol of text that is letters with prob 1-f (entropy h_letters each) and,
    with prob f, one of n_other non-letter symbols chosen uniformly; choice independent per symbol.
    An upper-bound style scenario (no structure in the non-letter parts)."""
    f = frac_other
    hb = 0.0 if f in (0.0, 1.0) else -(f * math.log2(f) + (1 - f) * math.log2(1 - f))
    return (1 - f) * h_letters + f * math.log2(n_other) + hb


def plugin_conditional_entropies(text: str, max_order: int) -> List[float]:
    """Plug-in estimates of H(X1), H(X2|X1), ..., H(Xk|X1..Xk-1) from letter k-gram counts (bits).

    Plug-in estimates are biased low, which keeps a lower bound built from them conservative.
    """
    import numpy as np

    x = np.frombuffer(text.encode("ascii"), dtype=np.uint8).astype(np.int64) - 65
    out: List[float] = []
    prev_joint = 0.0
    for k in range(1, max_order + 1):
        n = len(x) - k + 1
        code = np.zeros(n, dtype=np.int64)
        for j in range(k):
            code = code * 26 + x[j:j + n]
        cnt = np.bincount(code)
        cnt = cnt[cnt > 0].astype(float)
        p = cnt / cnt.sum()
        joint = float(-(p * np.log2(p)).sum())
        out.append(joint - prev_joint)
        prev_joint = joint
    return out


def fragment_entropy_lower_bound(cond: Sequence[float], tail_bound: float, n: int) -> float:
    """Lower bound on the entropy per letter of an n-letter fragment with no preceding context:
    (H(X1) + H(X2|X1) + ... + H(Xk|X<k) + (n - k) * tail_bound) / n, using the first k measured
    conditional entropies and `tail_bound` (a long-context lower bound) for the remaining letters.
    Valid because conditional entropy cannot increase with more context."""
    k = min(len(cond), n)
    return (sum(cond[:k]) + (n - k) * tail_bound) / n


def crossover_entropy(log2_c: float, n: int, m: int, correction: float = 0.0) -> float:
    """Entropy per letter at which the expected number of meaningful decryptions equals 1."""
    return math.log2(m) - (log2_c + correction) / n
