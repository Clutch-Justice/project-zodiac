"""Homophonic substitution solver (simulated annealing over symbol -> letter keys).

Model: each cipher symbol stands for exactly one plaintext letter; several symbols may share a
letter (homophones). Monoalphabetic substitution is the special case with one symbol per letter;
the solver does not impose that constraint. The objective is the n-gram language-model score of
the decryption (src/zodiac/lm.py). Nothing about any specific cipher's key is built in.
"""
from __future__ import annotations

from dataclasses import dataclass
from typing import Dict, List, Sequence

import numpy as np

from .lm import NgramLM


def symbol_ids(ct: Sequence[str]) -> tuple[np.ndarray, List[str]]:
    """Map a ciphertext (sequence of symbol tokens) to ids 0..S-1 in order of first appearance."""
    alphabet: List[str] = []
    index: Dict[str, int] = {}
    ids = []
    for s in ct:
        if s not in index:
            index[s] = len(alphabet)
            alphabet.append(s)
        ids.append(index[s])
    return np.array(ids, dtype=np.int64), alphabet


class FastScorer:
    """Scores many decryptions of one fixed-length text with one gather per call."""

    def __init__(self, lm: NgramLM, length: int):
        n = lm.order
        A = lm.A
        self.L = length
        offs = np.cumsum([0] + [len(t) for t in lm.tables[:-1]])
        self.big = np.concatenate(lm.tables)
        G = np.full((length, n), length, dtype=np.int64)  # index `length` = padding cell (value 0)
        W = np.zeros((length, n), dtype=np.int64)
        off = np.zeros(length, dtype=np.int64)
        for i in range(length):
            k = min(i + 1, n)
            idx = list(range(i - k + 1, i + 1))
            G[i, :k] = idx
            W[i, :k] = [A ** (k - 1 - j) for j in range(k)]
            off[i] = offs[k - 1]
        self.G, self.W, self.off = G, W, off

    def __call__(self, pt: np.ndarray) -> float:
        ext = np.append(pt, 0)
        code = (ext[self.G] * self.W).sum(1) + self.off
        return float(self.big[code].sum(dtype=np.float64))

    def partial(self, pts: np.ndarray, positions: np.ndarray) -> np.ndarray:
        """Sum over `positions` only of the per-position log10 terms, for each row of (B, L)."""
        ext = np.concatenate([pts, np.zeros((pts.shape[0], 1), dtype=pts.dtype)], axis=1)
        G = self.G[positions]
        code = (ext[:, G] * self.W[positions]).sum(2) + self.off[positions]
        return self.big[code].sum(1, dtype=np.float64)

    def affected(self, ids: np.ndarray, symbol: int) -> np.ndarray:
        """Positions whose n-gram term includes an occurrence of `symbol`."""
        occ = np.flatnonzero(ids == symbol)
        n = self.G.shape[1]
        pos = (occ[:, None] + np.arange(n)[None, :]).ravel()
        return np.unique(pos[pos < self.L])

    def batch(self, pts: np.ndarray) -> np.ndarray:
        """Scores of each row of a (B, L) array of decryptions."""
        ext = np.concatenate([pts, np.zeros((pts.shape[0], 1), dtype=pts.dtype)], axis=1)
        code = (ext[:, self.G] * self.W).sum(2) + self.off
        return self.big[code].sum(1, dtype=np.float64)


@dataclass
class RestartResult:
    score: float
    plaintext: str
    key: List[int]


def gibbs_anneal(ids: np.ndarray, lm: NgramLM, rng: np.random.Generator, restarts: int, sweeps: int,
                 t_start: float, t_end: float, sym_class: np.ndarray | None = None) -> List[RestartResult]:
    """Annealed Gibbs sampling over keys.

    One sweep visits every symbol once in random order; for the visited symbol all 26 letters are
    scored and one is drawn with probability proportional to 10 ** (score / T). T falls
    geometrically from t_start to t_end over the sweeps (scores are log10). Each restart returns
    the best key it visited.

    sym_class (optional, one entry per symbol): symbols in the same class must get different
    letters (injective families, Phase 5 preregistration). Letters held by another symbol of the
    same class get probability 0; the starting key is injective within each class. With
    sym_class=None the behaviour is exactly the unconstrained Phase 2 sampler.
    """
    A = lm.A
    S = int(ids.max()) + 1
    scorer = FastScorer(lm, len(ids))
    letters = np.arange(A)
    aff = [scorer.affected(ids, s) for s in range(S)]
    out: List[RestartResult] = []
    if sym_class is not None:
        sym_class = np.asarray(sym_class)
        members = [np.flatnonzero(sym_class == sym_class[s]) for s in range(S)]
        if max(len(m) for m in members) > A:
            raise ValueError("more symbols in one injective class than letters")
    for _ in range(restarts):
        if sym_class is None:
            key = rng.integers(0, A, size=S)
        else:
            key = np.empty(S, dtype=np.int64)
            for c in np.unique(sym_class):
                m = np.flatnonzero(sym_class == c)
                key[m] = rng.permutation(A)[:len(m)]
        cur = scorer(key[ids])
        best, best_key = cur, key.copy()
        for sw in range(sweeps):
            T = t_start * (t_end / t_start) ** (sw / max(1, sweeps - 1))
            for s in rng.permutation(S):
                keys = np.repeat(key[None, :], A, axis=0)
                keys[:, s] = letters
                part = scorer.partial(keys[:, ids], aff[s])
                sc = cur - part[key[s]] + part  # full score for each letter choice
                if sym_class is not None:
                    others = members[s][members[s] != s]
                    sc = sc.copy()
                    sc[key[others]] = -np.inf
                w = (sc - sc.max()) / T
                p = np.power(10.0, w)
                p /= p.sum()
                key[s] = rng.choice(A, p=p)
                cur = float(sc[key[s]])
                if cur > best:
                    best, best_key = cur, key.copy()
        out.append(RestartResult(best, lm.decode(best_key[ids]), [int(v) for v in best_key]))
    return out


def gibbs_anneal_batched(ids: np.ndarray, lm: NgramLM, rng: np.random.Generator, restarts: int, sweeps: int,
                         t_start: float, t_end: float, sym_class: np.ndarray | None = None) -> List[RestartResult]:
    """The same annealed Gibbs sampler as `gibbs_anneal`, with all restarts advanced in lockstep.

    Identical model, moves, temperature schedule and injectivity rule; the restarts are independent
    chains that share the visiting order of each sweep and draw letters with the Gumbel-max trick
    (exactly the same conditional distribution). Random streams differ from `gibbs_anneal`, so results
    are equal in distribution, not bit for bit. Used from Phase 5 on (vectorised for speed).
    """
    A = lm.A
    R = restarts
    S = int(ids.max()) + 1
    scorer = FastScorer(lm, len(ids))
    aff = [scorer.affected(ids, s) for s in range(S)]
    Gs = [scorer.G[a] for a in aff]
    Ws = [scorer.W[a] for a in aff]
    Os = [scorer.off[a] for a in aff]
    letters = np.arange(A)
    if sym_class is not None:
        sym_class = np.asarray(sym_class)
        others = [np.flatnonzero((sym_class == sym_class[s]) & (np.arange(S) != s)) for s in range(S)]
        key = np.empty((R, S), dtype=np.int64)
        for c in np.unique(sym_class):
            m = np.flatnonzero(sym_class == c)
            if len(m) > A:
                raise ValueError("more symbols in one injective class than letters")
            for r in range(R):
                key[r, m] = rng.permutation(A)[:len(m)]
    else:
        key = rng.integers(0, A, size=(R, S))
    L = len(ids)
    cur = scorer.batch(key[:, ids])
    best = cur.copy()
    best_key = key.copy()
    ln10 = np.log(10.0)
    rows = np.arange(R)
    for sw in range(sweeps):
        T = t_start * (t_end / t_start) ** (sw / max(1, sweeps - 1))
        for s in rng.permutation(S):
            pt = key[:, ids]                                     # (R, L)
            ext = np.concatenate([pt, np.zeros((R, 1), dtype=pt.dtype)], axis=1)
            dec = np.repeat(ext[:, None, :], A, axis=1)          # (R, A, L+1)
            dec[:, :, :L][:, :, ids == s] = letters[None, :, None]
            code = (dec[:, :, Gs[s]] * Ws[s]).sum(3) + Os[s]     # (R, A, |aff|)
            part = scorer.big[code].sum(2, dtype=np.float64)     # (R, A)
            sc = cur[:, None] - part[rows, key[:, s]][:, None] + part
            if sym_class is not None and len(others[s]):
                used = key[:, others[s]]                         # (R, k)
                mask = np.zeros((R, A), dtype=bool)
                mask[np.repeat(rows, used.shape[1]), used.ravel()] = True
                sc = np.where(mask, -np.inf, sc)
            g = sc * (ln10 / T) - np.log(-np.log(rng.random((R, A))))
            choice = g.argmax(1)
            key[:, s] = choice
            cur = sc[rows, choice]
            imp = cur > best
            if imp.any():
                best[imp] = cur[imp]
                best_key[imp] = key[imp]
    return [RestartResult(float(best[r]), lm.decode(best_key[r][ids]), [int(v) for v in best_key[r]]) for r in range(R)]


# ---------------------------------------------------------------- amendment 4: crib constraint (A1, A2)

@dataclass
class CribRestartResult(RestartResult):
    position: int  # 0-based start of the crib in the best decryption; -1 if no position is consistent


def crib_positions(ids: np.ndarray, crib_codes: np.ndarray) -> List[int]:
    """Start positions at which the crib can sit under a homophonic key: no cipher symbol inside the window may
    have to stand for two different plaintext letters."""
    k, L = len(crib_codes), len(ids)
    out = []
    for q in range(L - k + 1):
        seen: Dict[int, int] = {}
        if all(seen.setdefault(int(ids[q + j]), int(crib_codes[j])) == int(crib_codes[j]) for j in range(k)):
            out.append(q)
    return out


def gibbs_anneal_batched_crib(ids: np.ndarray, lm: NgramLM, rng: np.random.Generator, restarts: int, sweeps: int,
                              t_start: float, t_end: float, crib: str) -> List[CribRestartResult]:
    """`gibbs_anneal_batched` (homophonic, no injectivity) with the decryption forced to contain `crib`.

    The state of each restart is (crib position q, key). While q holds, the symbols inside the window [q, q+len)
    are clamped to the crib letters and only the other symbols are resampled. Once per sweep, before the symbol
    moves, q is resampled over every consistent position: each candidate releases the current window's symbols
    (they keep their letters) and clamps the candidate window's symbols; candidates are drawn with probability
    proportional to 10 ** (score / T) (Gumbel-max), the same rule and temperature as the symbol moves. Each restart
    returns the best (score, key, q) it visited, so the statistic is maximised over crib positions as amendment 4
    requires. If no position is consistent every restart returns score -inf and position -1.
    """
    A, R, L = lm.A, restarts, len(ids)
    S = int(ids.max()) + 1
    cc = lm.encode(crib)
    Q = crib_positions(ids, cc)
    if not Q:
        return [CribRestartResult(float("-inf"), "", [], -1) for _ in range(R)]
    k = len(cc)
    # clamp table: for candidate position index qi, the (symbol, letter) pairs it fixes
    clamp_sym = [np.unique(ids[q:q + k]) for q in Q]
    clamp_let = [np.array([cc[int(np.flatnonzero(ids[q:q + k] == s_)[0])] for s_ in cs]) for q, cs in zip(Q, clamp_sym)]
    clamped_mask = np.zeros((len(Q), S), dtype=bool)
    for qi, cs in enumerate(clamp_sym):
        clamped_mask[qi, cs] = True
    scorer = FastScorer(lm, L)
    aff = [scorer.affected(ids, s) for s in range(S)]
    Gs = [scorer.G[a] for a in aff]
    Ws = [scorer.W[a] for a in aff]
    Os = [scorer.off[a] for a in aff]
    letters = np.arange(A)
    rows = np.arange(R)
    ln10 = np.log(10.0)

    def apply(key: np.ndarray, qi: np.ndarray) -> np.ndarray:
        out = key.copy()
        for r in range(len(qi)):
            out[r, clamp_sym[qi[r]]] = clamp_let[qi[r]]
        return out

    qi = rng.integers(0, len(Q), size=R)
    key = apply(rng.integers(0, A, size=(R, S)), qi)
    cur = scorer.batch(key[:, ids])
    best, best_key, best_q = cur.copy(), key.copy(), qi.copy()
    nQ = len(Q)
    for sw in range(sweeps):
        T = t_start * (t_end / t_start) ** (sw / max(1, sweeps - 1))
        # position move
        cand = np.repeat(key[:, None, :], nQ, axis=1)               # (R, nQ, S)
        for j in range(nQ):
            cand[:, j, clamp_sym[j]] = clamp_let[j]
        sc = scorer.batch(cand[:, :, ids].reshape(R * nQ, L)).reshape(R, nQ)
        g = sc * (ln10 / T) - np.log(-np.log(rng.random((R, nQ))))
        qi = g.argmax(1)
        key = cand[rows, qi]
        cur = sc[rows, qi]
        imp = cur > best
        if imp.any():
            best[imp], best_key[imp], best_q[imp] = cur[imp], key[imp], qi[imp]
        fixed = clamped_mask[qi]                                     # (R, S)
        # symbol moves (clamped symbols keep their crib letter)
        for s in rng.permutation(S):
            free = ~fixed[:, s]
            if not free.any():
                continue
            pt = key[:, ids]
            ext = np.concatenate([pt, np.zeros((R, 1), dtype=pt.dtype)], axis=1)
            dec = np.repeat(ext[:, None, :], A, axis=1)
            dec[:, :, :L][:, :, ids == s] = letters[None, :, None]
            code = (dec[:, :, Gs[s]] * Ws[s]).sum(3) + Os[s]
            part = scorer.big[code].sum(2, dtype=np.float64)
            scs = cur[:, None] - part[rows, key[:, s]][:, None] + part
            g = scs * (ln10 / T) - np.log(-np.log(rng.random((R, A))))
            choice = np.where(free, g.argmax(1), key[:, s])
            key[:, s] = choice
            cur = np.where(free, scs[rows, choice], cur)
            imp = cur > best
            if imp.any():
                best[imp], best_key[imp], best_q[imp] = cur[imp], key[imp], qi[imp]
    return [CribRestartResult(float(best[r]), lm.decode(best_key[r][ids]), [int(v) for v in best_key[r]],
                              int(Q[best_q[r]])) for r in range(R)]
