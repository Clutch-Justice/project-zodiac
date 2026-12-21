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
LETTERS = "ABCDEFGHIJKLMNOPQRSTUVWXYZ"
LETTERS_DIGITS = LETTERS + "0123456789"   # amendment 4, configuration A3 (36 plaintext symbols)
_NONALPHA = re.compile(r"[^A-Z]")
_NONALNUM = re.compile(r"[^A-Z0-9]")


def letters_only(text: str) -> str:
    return _NONALPHA.sub("", text.upper())


def letters_digits_only(text: str) -> str:
    """Letters (case-folded) and digits kept, everything else removed (amendment 4, A3)."""
    return _NONALNUM.sub("", text.upper())


def encode(s: str) -> np.ndarray:
    return np.frombuffer(s.encode("ascii"), dtype=np.uint8).astype(np.int64) - 65


def decode(x: Iterable[int]) -> str:
    return "".join(chr(65 + int(c)) for c in x)


def brown_letters(zip_path: Path, keep_digits: bool = False) -> Dict[str, str]:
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
            out[fid] = (letters_digits_only if keep_digits else letters_only)(" ".join(words))
    return out


def _codes(x: np.ndarray, k: int, base: int = A) -> np.ndarray:
    """Integer code of every length-k window of x."""
    n = len(x) - k + 1
    c = np.zeros(n, dtype=np.int64)
    for j in range(k):
        c = c * base + x[j:j + n]
    return c


class NgramLM:
    """alphabet: the plaintext symbols, in code order. Default: the 26 letters (every model before amendment 4).
    Amendment 4 (A3) uses LETTERS_DIGITS (36 symbols); its tables are kept as float32 in memory to halve their size
    and every sum is taken in float64, so values equal a float32-rounded model summed as in Phase 5."""

    def __init__(self, order: int, alphabet: str = LETTERS):
        if order < 1:
            raise ValueError("order >= 1")
        self.order = order
        self.alphabet = alphabet
        self.A = len(alphabet)
        self._lut = np.full(256, -1, dtype=np.int64)
        for i, ch in enumerate(alphabet):
            self._lut[ord(ch)] = i
        # tables[k-1][code of k letters] = log10 P(last | previous k-1), k = 1..order
        self.tables: List[np.ndarray] = []

    def encode(self, s: str) -> np.ndarray:
        x = self._lut[np.frombuffer(s.encode("ascii"), dtype=np.uint8)]
        if (x < 0).any():
            raise ValueError("symbol outside the model's alphabet")
        return x

    def decode(self, x: Iterable[int]) -> str:
        return "".join(self.alphabet[int(c)] for c in x)

    def fit(self, texts: Iterable[str]) -> "NgramLM":
        A = self.A
        counts = [np.zeros(A ** k, dtype=np.float64) for k in range(1, self.order + 1)]
        for t in texts:
            x = self.encode(t)
            for k in range(1, self.order + 1):
                if len(x) >= k:
                    counts[k - 1] += np.bincount(_codes(x, k, A), minlength=A ** k)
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
            counts[k - 1] = None  # free memory (36-symbol models)
        self.tables = [np.log10(q).astype(np.float64) for q in probs]
        return self

    def score(self, x: np.ndarray) -> float:
        """Total log10 probability of an encoded letter string."""
        n = self.order
        L = len(x)
        total = 0.0
        for i in range(min(n - 1, L)):
            total += float(self.tables[i][_codes(x[: i + 1], i + 1, self.A)[0]])
        if L >= n:
            total += self.tables[n - 1][_codes(x, n, self.A)].sum(dtype=np.float64)
        return float(total)

    def score_str(self, s: str) -> float:
        return self.score(self.encode(s))

    def per_char(self, s: str) -> float:
        return self.score_str(s) / len(s)

    def save(self, path: Path) -> None:
        extra = {} if self.alphabet == LETTERS else {"alphabet": np.array(self.alphabet)}
        np.savez_compressed(path, order=self.order, **extra, **{f"t{k}": t for k, t in enumerate(self.tables)})

    def rounded_float32(self) -> "NgramLM":
        """Copy whose tables are rounded to float32 precision (stored as float64). Builds on different
        platforms can differ in the last bit of float64 log10 values; rounding makes them identical
        (amendment 1, Phase 5)."""
        m = NgramLM(self.order, self.alphabet)
        m.tables = [t.astype(np.float32).astype(np.float64) for t in self.tables]
        return m

    def float32_tables(self) -> "NgramLM":
        """Copy whose tables are stored as float32 (amendment 4, A3: same values as rounded_float32, half the memory)."""
        m = NgramLM(self.order, self.alphabet)
        m.tables = [t.astype(np.float32) for t in self.tables]
        return m

    @classmethod
    def load(cls, path: Path) -> "NgramLM":
        z = np.load(path)
        m = cls(int(z["order"]), str(z["alphabet"]) if "alphabet" in z.files else LETTERS)
        m.tables = [z[f"t{k}"] for k in range(m.order)]
        return m
