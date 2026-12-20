"""Letter n-gram language model (primary score).

Interpolated Witten-Bell n-gram model over the 26 letters A-Z, no spaces (the ciphers carry no
word divisions). Trained on letters extracted from a documented corpus (Phase 2: the Brown
Corpus, 1961 American English). Scores are log10 probabilities.

The first n-1 letters of a string are scored with lower-order models (the string is treated as a
fragment, so no sentence-start padding is used).
"""
from __future__ import annotations

import re
import zipfile
from pathlib import Path
from typing import Dict, Iterable, List

import numpy as np

A = 26
_NONALPHA = re.compile(r"[^A-Z]")


def letters_only(text: str) -> str:
    return _NONALPHA.sub("", text.upper())


def encode(s: str) -> np.ndarray:
    return np.frombuffer(s.encode("ascii"), dtype=np.uint8).astype(np.int64) - 65


def decode(x: Iterable[int]) -> str:
    return "".join(chr(65 + int(c)) for c in x)


def brown_letters(zip_path: Path) -> Dict[str, str]:
    """Brown Corpus (NLTK distribution): file id -> letters of the untagged text.

    Tokens are `word/tag`; the tag is dropped. Returns only the 500 text files (ca01 .. cr09).
    """
    out: Dict[str, str] = {}
    with zipfile.ZipFile(zip_path) as z:
        for name in sorted(z.namelist()):
            fid = name.rsplit("/", 1)[-1]
            if not re.fullmatch(r"c[a-r]\d\d", fid):
                continue
            raw = z.read(name).decode("latin-1")
            words = [tok.rsplit("/", 1)[0] for tok in raw.split()]
            out[fid] = letters_only(" ".join(words))
    return out


def _codes(x: np.ndarray, k: int) -> np.ndarray:
    """Integer code of every length-k window of x."""
    n = len(x) - k + 1
    c = np.zeros(n, dtype=np.int64)
    for j in range(k):
        c = c * A + x[j:j + n]
    return c


class NgramLM:
    def __init__(self, order: int):
        if order < 1:
            raise ValueError("order >= 1")
        self.order = order
        # tables[k-1][code of k letters] = log10 P(last | previous k-1), k = 1..order
        self.tables: List[np.ndarray] = []

    def fit(self, texts: Iterable[str]) -> "NgramLM":
        counts = [np.zeros(A ** k, dtype=np.float64) for k in range(1, self.order + 1)]
        for t in texts:
            x = encode(t)
            for k in range(1, self.order + 1):
                if len(x) >= k:
                    counts[k - 1] += np.bincount(_codes(x, k), minlength=A ** k)
        # unigram: add-one
        p = (counts[0] + 1.0) / (counts[0].sum() + A)
        probs = [p]
        for k in range(2, self.order + 1):
            c = counts[k - 1].reshape(A ** (k - 1), A)
            ch = c.sum(1, keepdims=True)
            th = (c > 0).sum(1, keepdims=True).astype(np.float64)
            lower = probs[-1].reshape(A ** (k - 2) if k > 2 else 1, A)
            # lower-order context = history without its first letter
            lower_rows = lower[np.arange(A ** (k - 1)) % (A ** (k - 2))] if k > 2 else np.broadcast_to(lower, c.shape)
            with np.errstate(invalid="ignore", divide="ignore"):
                pk = np.where(ch > 0, (c + th * lower_rows) / (ch + th), lower_rows)
            probs.append(pk.reshape(-1))
        self.tables = [np.log10(q).astype(np.float64) for q in probs]
        return self

    def score(self, x: np.ndarray) -> float:
        """Total log10 probability of an encoded letter string."""
        n = self.order
        L = len(x)
        total = 0.0
        for i in range(min(n - 1, L)):
            total += self.tables[i][_codes(x[: i + 1], i + 1)[0]]
        if L >= n:
            total += self.tables[n - 1][_codes(x, n)].sum()
        return float(total)

    def score_str(self, s: str) -> float:
        return self.score(encode(s))

    def per_char(self, s: str) -> float:
        return self.score_str(s) / len(s)

    def save(self, path: Path) -> None:
        np.savez_compressed(path, order=self.order, **{f"t{k}": t for k, t in enumerate(self.tables)})

    def rounded_float32(self) -> "NgramLM":
        """Copy whose tables are rounded to float32 precision (stored as float64). Builds on different
        platforms can differ in the last bit of float64 log10 values; rounding makes them identical
        (amendment 1, Phase 5)."""
        m = NgramLM(self.order)
        m.tables = [t.astype(np.float32).astype(np.float64) for t in self.tables]
        return m

    @classmethod
    def load(cls, path: Path) -> "NgramLM":
        z = np.load(path)
        m = cls(int(z["order"]))
        m.tables = [z[f"t{k}"] for k in range(m.order)]
        return m
