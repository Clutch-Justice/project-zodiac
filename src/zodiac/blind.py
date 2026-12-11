"""Blind-solve one ciphertext window and measure the result against the hidden truth.

The solver sees only the ciphertext symbols. Truth is used afterwards, for scoring only.
"""
from __future__ import annotations

from collections import Counter
from functools import lru_cache
from typing import Dict, List, Sequence

import numpy as np

from .lm import A, NgramLM, encode
from .solver import gibbs_anneal, symbol_ids


@lru_cache(maxsize=2)
def load_lm(path: str) -> NgramLM:
    return NgramLM.load(path)


def random_homophonic_key(freq: Sequence[float], n_symbols: int) -> np.ndarray:
    """Homophones per letter allocated in proportion to `freq` (at least one each), total n_symbols."""
    f = np.asarray(freq, dtype=float)
    k = np.ones(A, dtype=int)
    while k.sum() < n_symbols:
        k[np.argmax(f / k)] += 1
    return k


def encipher(pt: str, k: np.ndarray, rng: np.random.Generator) -> List[str]:
    base = np.concatenate([[0], np.cumsum(k)[:-1]])
    return [f"s{base[c] + rng.integers(k[c])}" for c in encode(pt)]


def solve_window(ct: Sequence[str], truth: str, lm_path: str, seed: int, restarts: int, sweeps: int,
                 tau_start: float, tau_end: float) -> Dict:
    lm = load_lm(lm_path)
    rng = np.random.default_rng(seed)
    ids, alphabet = symbol_ids(list(ct))
    L = len(ids)
    res = gibbs_anneal(ids, lm, rng, restarts, sweeps, tau_start * L, tau_end * L)
    best = max(res, key=lambda r: r.score)
    truth_score = lm.score_str(truth)
    acc = float(np.mean([a == b for a, b in zip(best.plaintext, truth)]))
    # distinct restart outputs plus the truth, ranked by score (1 = best)
    pool = {r.plaintext: r.score for r in res}
    pool.setdefault(truth, truth_score)
    ranked = sorted(pool.items(), key=lambda kv: -kv[1])
    truth_rank = 1 + sum(1 for p, s in ranked if s > truth_score + 1e-9)
    conv = Counter(r.plaintext for r in res)[best.plaintext] / len(res)
    return {
        "length": L, "distinct_symbols": len(alphabet),
        "best_plaintext": best.plaintext, "best_score_per_char": best.score / L,
        "truth": truth, "truth_score_per_char": truth_score / L,
        "char_accuracy": acc, "exact": best.plaintext == truth,
        "best_ge_truth": best.score >= truth_score - 1e-9,
        "truth_rank": truth_rank, "pool_size": len(ranked),
        "distinct_restart_outputs": len({r.plaintext for r in res}),
        "convergence": conv,
    }
