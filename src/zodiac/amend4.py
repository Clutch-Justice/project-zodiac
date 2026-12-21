"""Amendment 4 library (configs/prereg/amendment4_radians.yaml, frozen 2026-12-21).

Configurations (Z32, homophonic only):
  A1_crib_RADIANS   26 letters, decryption forced to contain RADIANS (solver maximises over positions)
  A2_crib_INCHES    26 letters, decryption forced to contain INCHES
  A3_letters_digits 36 symbols (letters + digits), no crib

A1/A2 score with the frozen Phase 5 letter model; A3 with a new order-5 model over 36 symbols built from the
Brown training split with digits kept (same Witten-Bell smoothing), stored as float32 tables.

Nothing here reads Z32's glyphs except through phase5.load_variants, and step 1 uses only a variant's length and
distinct-symbol count. Safety: no function here measures or converts an angle or a length; target outputs are
written by the target step only, and only to private/amendment4/.
"""
from __future__ import annotations

import functools
import re
from pathlib import Path
from typing import Dict, Tuple

import numpy as np

from . import phase5 as P
from .lm import LETTERS, LETTERS_DIGITS, NgramLM, brown_letters
from .runmeta import ROOT, sha256_file
from .solver import crib_positions, gibbs_anneal_batched, gibbs_anneal_batched_crib

CONFIGS = {
    "A1_crib_RADIANS": {"alphabet": "letters26", "crib": "RADIANS"},
    "A2_crib_INCHES": {"alphabet": "letters26", "crib": "INCHES"},
    "A3_letters_digits": {"alphabet": "letters_digits36", "crib": None},
}
ALPHABETS = {"letters26": LETTERS, "letters_digits36": LETTERS_DIGITS}
MODEL36_FILE = ROOT / "corpora" / "models" / "brown36_order5_f32.npz"
BROWN_ZIP = ROOT / "corpora" / "brown_raw" / "brown.zip"


def check_frozen() -> Dict:
    """Load amendment 4 (hash-checked) and confirm the configuration list matches it."""
    a = P.load_amendment4()
    if set(a["configurations"]) != set(CONFIGS):
        raise RuntimeError("configuration list differs from amendment 4")
    for name, c in CONFIGS.items():
        frozen = a["configurations"][name].get("crib")
        if frozen != (c["crib"] or "none"):
            raise RuntimeError(f"{name}: crib {frozen!r} in amendment 4, {c['crib']!r} here")
    return a


# ---------------------------------------------------------------- 36-symbol model

def brown36_split(zip_path: Path = BROWN_ZIP) -> Tuple[Dict[str, str], Dict[str, str]]:
    """Brown texts with letters and digits kept: (training, held-out); held-out = ids ending in 0 (as Phase 2)."""
    texts = brown_letters(zip_path, keep_digits=True)
    held = {k: v for k, v in texts.items() if k.endswith("0")}
    train = {k: v for k, v in texts.items() if not k.endswith("0")}
    return train, held


def build_model36(order: int = 5) -> NgramLM:
    train, _ = brown36_split()
    return NgramLM(order, LETTERS_DIGITS).fit(train.values()).float32_tables()


@functools.lru_cache(maxsize=2)
def get_model(alphabet: str, model_file: str) -> NgramLM:
    m = NgramLM.load(Path(model_file))
    if m.alphabet != ALPHABETS[alphabet]:
        raise RuntimeError(f"{model_file}: alphabet does not match {alphabet}")
    if alphabet == "letters_digits36":
        m = m.float32_tables()  # stored float32; keep float32 in memory (sums are float64)
    return m


def verify_model36(want_sha: str) -> str:
    got = sha256_file(MODEL36_FILE)
    if got != want_sha:
        raise RuntimeError(f"36-symbol model hash {got} != {want_sha}")
    return got


# ---------------------------------------------------------------- solving

def solve_config(ids: np.ndarray, config: str, lm: NgramLM, rng: np.random.Generator, st: Dict) -> Dict:
    """Best restart of one configuration on one symbol sequence. Returns score per symbol, plaintext, crib position.

    Solver: the Phase 5 batched homophonic sampler with the amended settings `st`; A1/A2 add the crib constraint."""
    c = CONFIGS[config]
    N = len(ids)
    t0, t1 = st["tau_start_per_letter"] * N, st["tau_end_per_letter"] * N
    if c["crib"]:
        res = gibbs_anneal_batched_crib(ids, lm, rng, st["restarts"], st["sweeps"], t0, t1, c["crib"])
    else:
        res = gibbs_anneal_batched(ids, lm, rng, st["restarts"], st["sweeps"], t0, t1)
    b = max(res, key=lambda x: x.score)
    return {"s": b.score / N, "pt": b.plaintext, "pos": getattr(b, "position", None)}


# ---------------------------------------------------------------- synthetic plaintexts (corpus only)

@functools.lru_cache(maxsize=1)
def heldout_running(keep_digits: bool) -> str:
    _, held = brown36_split()
    if keep_digits:
        return "".join(v for _, v in sorted(held.items()))
    return "".join(re.sub(r"[0-9]", "", v) for _, v in sorted(held.items()))


def train_freq(alphabet: str) -> np.ndarray:
    train, _ = brown36_split()
    allt = "".join(train.values())
    if alphabet == "letters26":
        allt = re.sub(r"[0-9]", "", allt)
    syms = ALPHABETS[alphabet]
    lut = {ch: i for i, ch in enumerate(syms)}
    cnt = np.bincount([lut[ch] for ch in allt], minlength=len(syms)).astype(float)
    return cnt / cnt.sum()


@functools.lru_cache(maxsize=4)
def heldout_occurrences(word: str, zip_path: Path = BROWN_ZIP) -> Tuple[int, ...]:
    """Start offsets, in heldout_running(False), of held-out tokens that are exactly `word` (case-folded), so that
    letter runs inside longer words (e.g. WINCHESTER) are not counted."""
    import zipfile

    from .lm import letters_only

    per_file = {}
    with zipfile.ZipFile(zip_path) as z:
        for name in z.namelist():
            fid = name.rsplit("/", 1)[-1]
            if re.fullmatch(r"c[a-r]\d0", fid):
                per_file[fid] = [tok.rsplit("/", 1)[0] for tok in z.read(name).decode("latin-1").split()]
    out, pos = [], 0
    for fid in sorted(per_file):
        for w in per_file[fid]:
            lw = letters_only(w)
            if lw == word:
                out.append(pos)
            pos += len(lw)
    run = heldout_running(False)
    if pos != len(run) or any(run[o:o + len(word)] != word for o in out):
        raise RuntimeError("token offsets do not match the held-out running text")
    return tuple(out)


def draw_positive(config: str, N: int, rng: np.random.Generator, crib_source: str = "insert") -> Dict:
    """One synthetic plaintext of length N for a configuration, from held-out Brown text only.

    A1/A2: a held-out running-text window with the crib written over a random position (amendment 4, step 2 rule
      for A1 when the corpus has fewer than 50 occurrences; the step-1 gate uses it for A2 too, see the gate config).
    A3: a held-out running-text window with digits kept and at least one digit.
    """
    c = CONFIGS[config]
    if c["crib"] and crib_source == "heldout_occurrences":
        # step 2, A2 (PI decision 2026-12-21, "Use held-out only"): a held-out window that contains the word,
        # occurrence and offset drawn uniformly among windows that hold the whole word
        run = heldout_running(False)
        occ = heldout_occurrences(c["crib"])
        if not occ:
            raise RuntimeError(f"no held-out occurrence of {c['crib']}")
        k = len(c["crib"])
        while True:
            o = occ[int(rng.integers(0, len(occ)))]
            q = int(rng.integers(0, N - k + 1))       # crib position inside the window
            s = o - q
            if 0 <= s <= len(run) - N:
                return {"plaintext": run[s:s + N], "crib_position": q, "source": f"heldout@{s}"}
    if c["crib"]:
        run = heldout_running(False)
        s = int(rng.integers(0, len(run) - N + 1))
        w = list(run[s:s + N])
        q = int(rng.integers(0, N - len(c["crib"]) + 1))
        w[q:q + len(c["crib"])] = c["crib"]
        return {"plaintext": "".join(w), "crib_position": q, "source": f"heldout@{s}"}
    run = heldout_running(True)
    while True:
        s = int(rng.integers(0, len(run) - N + 1))
        w = run[s:s + N]
        if any(ch.isdigit() for ch in w):
            return {"plaintext": w, "crib_position": None, "source": f"heldout36@{s}"}


def encipher_homophonic(pt: str, alphabet: str, rng: np.random.Generator, freq: np.ndarray,
                        K_range: Tuple[int, int]) -> np.ndarray:
    """Phase 5 homophonic encipherment (K homophones in total, shared by frequency, at least one per symbol)."""
    syms = ALPHABETS[alphabet]
    lut = {ch: i for i, ch in enumerate(syms)}
    x = np.array([lut[ch] for ch in pt], dtype=np.int64)
    K = int(rng.integers(K_range[0], K_range[1] + 1))
    k = np.maximum(1, np.round(K * freq)).astype(np.int64)
    base = np.r_[0, np.cumsum(k)[:-1]]
    return base[x] + (rng.random(len(x)) * k[x]).astype(np.int64)


def matched_positive(config: str, N: int, S: int, rng: np.random.Generator, freq: np.ndarray,
                     K_range: Tuple[int, int], crib_source: str = "insert") -> Dict:
    """Synthetic positive matched to a variant: length N and exactly S distinct cipher symbols (redraw otherwise)."""
    tries = 0
    while True:
        tries += 1
        d = draw_positive(config, N, rng, crib_source)
        ct = encipher_homophonic(d["plaintext"], CONFIGS[config]["alphabet"], rng, freq, K_range)
        if len(np.unique(ct)) == S:
            return {**d, "ids": P.to_ids(ct), "tries": tries}


__all__ = ["CONFIGS", "ALPHABETS", "MODEL36_FILE", "check_frozen", "build_model36", "get_model", "verify_model36",
           "solve_config", "draw_positive", "matched_positive", "train_freq", "crib_positions"]
