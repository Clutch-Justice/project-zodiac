"""Construction-habit measurements for solved homophonic ciphers (Z408, Z340).

All functions take an aligned ciphertext (list of symbol tokens) and plaintext (letters), in the
order to be analysed (as written, or plaintext reading order). Null distributions keep the
plaintext and the cipher's own homophone sets fixed and redraw only the choice of homophone.
"""
from __future__ import annotations

from collections import Counter, defaultdict
from typing import Dict, List, Sequence

import numpy as np


def symbol_letters(ct: Sequence[str], pt: Sequence[str]) -> Dict[str, Counter]:
    out: Dict[str, Counter] = defaultdict(Counter)
    for c, p in zip(ct, pt):
        out[c][p] += 1
    return dict(out)


def conflicts(ct: Sequence[str], pt: Sequence[str]) -> Dict[str, Dict[str, int]]:
    """Symbols that decrypt to more than one letter in the alignment."""
    return {s: dict(c) for s, c in symbol_letters(ct, pt).items() if len(c) > 1}


def majority_key(ct: Sequence[str], pt: Sequence[str]) -> Dict[str, str]:
    return {s: c.most_common(1)[0][0] for s, c in symbol_letters(ct, pt).items()}


def homophone_sets(ct: Sequence[str], pt: Sequence[str]) -> Dict[str, List[str]]:
    """letter -> symbols whose majority letter it is (sorted by first appearance)."""
    key = majority_key(ct, pt)
    first = {}
    for i, s in enumerate(ct):
        first.setdefault(s, i)
    out: Dict[str, List[str]] = defaultdict(list)
    for s in sorted(key, key=lambda s: first[s]):
        out[key[s]].append(s)
    return dict(out)


def letter_sequences(ct: Sequence[str], pt: Sequence[str]) -> Dict[str, List[str]]:
    """letter -> the symbols used for it, in order."""
    out: Dict[str, List[str]] = defaultdict(list)
    for c, p in zip(ct, pt):
        out[p].append(c)
    return dict(out)


def cycle_stats(seqs: Dict[str, List[str]], min_homophones: int = 2) -> Dict[str, Dict[str, float]]:
    """Per letter: switch rate and cycle-period matches.

    switch: share of consecutive uses of the letter that change symbol.
    cycle_matches: count of i >= h with seq[i] == seq[i - h], h = number of distinct symbols used
    (a strict rotation through h homophones gives the maximum, n - h).
    """
    out = {}
    for letter, seq in seqs.items():
        h = len(set(seq))
        if h < min_homophones or len(seq) < 2:
            continue
        sw = sum(a != b for a, b in zip(seq, seq[1:])) / (len(seq) - 1)
        cm = sum(seq[i] == seq[i - h] for i in range(h, len(seq)))
        out[letter] = {"n": len(seq), "homophones": h, "switch_rate": sw, "cycle_matches": cm,
                       "cycle_max": max(0, len(seq) - h)}
    return out


def _totals(stats: Dict[str, Dict[str, float]]):
    n_pairs = sum(v["n"] - 1 for v in stats.values())
    switches = sum(v["switch_rate"] * (v["n"] - 1) for v in stats.values())
    cyc = sum(v["cycle_matches"] for v in stats.values())
    cyc_max = sum(v["cycle_max"] for v in stats.values())
    return switches / n_pairs if n_pairs else float("nan"), cyc / cyc_max if cyc_max else float("nan")


def cycle_null(seqs: Dict[str, List[str]], rng: np.random.Generator, n: int, min_homophones: int = 2):
    """Observed aggregate switch rate and cycle-match share, vs shuffles of each letter's symbol
    order (same counts per symbol). Returns observed values, null means and upper-tail p-values."""
    obs = _totals(cycle_stats(seqs, min_homophones))
    sims = np.empty((n, 2))
    keys = list(seqs)
    for i in range(n):
        sh = {k: list(rng.permutation(seqs[k])) for k in keys}
        sims[i] = _totals(cycle_stats(sh, min_homophones))
    p = [(1 + np.sum(sims[:, j] >= obs[j] - 1e-12)) / (n + 1) for j in range(2)]
    return {"switch_rate": obs[0], "cycle_match_share": obs[1],
            "null_switch_rate_mean": float(sims[:, 0].mean()), "null_cycle_match_share_mean": float(sims[:, 1].mean()),
            "p_switch_ge": float(p[0]), "p_cycle_ge": float(p[1]), "n_null": n}


def repeat_counts(ct: Sequence[str], max_distance: int) -> List[int]:
    """count[d-1] = number of i with ct[i] == ct[i + d], d = 1..max_distance."""
    return [sum(ct[i] == ct[i + d] for i in range(len(ct) - d)) for d in range(1, max_distance + 1)]


def repeat_null(ct: Sequence[str], pt: Sequence[str], rng: np.random.Generator, n: int, window: int):
    """Symbol repeats within distance `window` (as written) vs re-encipherment of the same plaintext
    choosing each letter's homophone uniformly at random from its observed set. Lower-tail p."""
    sets = homophone_sets(ct, pt)
    obs = sum(repeat_counts(ct, window))
    obs_adj = repeat_counts(ct, 1)[0]
    letters = list(pt)
    sims = np.empty((n, 2))
    for i in range(n):
        sim = [sets[p][rng.integers(len(sets[p]))] if p in sets else p for p in letters]
        rc = repeat_counts(sim, window)
        sims[i] = (sum(rc), rc[0])
    return {"window": window, "observed_repeats": obs, "null_mean": float(sims[:, 0].mean()),
            "p_le": float((1 + np.sum(sims[:, 0] <= obs)) / (n + 1)),
            "observed_adjacent": obs_adj, "null_adjacent_mean": float(sims[:, 1].mean()),
            "p_adjacent_le": float((1 + np.sum(sims[:, 1] <= obs_adj)) / (n + 1)), "n_null": n}


def spearman(x: Sequence[float], y: Sequence[float]) -> float:
    def ranks(v):
        v = np.asarray(v, dtype=float)
        order = v.argsort(kind="mergesort")
        r = np.empty(len(v))
        r[order] = np.arange(len(v))
        for val in np.unique(v):  # average ties
            m = v == val
            r[m] = r[m].mean()
        return r
    rx, ry = ranks(x), ranks(y)
    return float(np.corrcoef(rx, ry)[0, 1])
