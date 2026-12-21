"""Phase 5 library: everything the preregistration (PREREGISTRATION.md, configs/prereg/phase5.yaml) fixes.

Nothing here reads Z13 or Z32 except `load_variants`, which returns the frozen glyph-ID sequences.
Control generators use only (N, S), the variant's own sequence (C2), held-out Brown text and the
Z408/Z340 control ciphers.
"""
from __future__ import annotations

import functools
import json
import re
import zipfile
from pathlib import Path
from typing import Dict, List, Sequence, Tuple

import numpy as np
import yaml

from .controls import read_grid
from .lm import A, NgramLM, brown_letters, letters_only
from .runmeta import ROOT, sha256_file
from .solver import gibbs_anneal, gibbs_anneal_batched

PREREG_FILE = ROOT / "configs" / "prereg" / "phase5.yaml"
PREREG_SHA256 = "37fc3689158f1ec8ff95adbc108407235b277f874259be01913de86b21d63e13"
CONTROL_FAMILIES = ["C1_uniform", "C2_profile", "C3_english", "C4_zodiac_windows"]
# Amendment 3 (2026-12-21, Phase 8 finding R-04): matched replacement for C1. Loaded only where named; not merged
# into earlier runs' settings, so their results, seeds and ledger keys are unchanged.
C1M = "C1m_surjective"
AMENDMENT3 = ("configs/prereg/phase5_amendment3.yaml", "7add18522458f4f7a3815ff99714b58e212d2fb644461f5926ce0b0395625b81")


# Amendment 4 (2026-12-21): radians/crib and letters+digits tests for Z32. Loaded only by its own steps.
AMENDMENT4 = ("configs/prereg/amendment4_radians.yaml", "2759ea389825c6b3510c90c2dfff2c00a9f18513372d1a0254af6dbed7a25e56")


def load_amendment4() -> Dict:
    got = sha256_file(ROOT / AMENDMENT4[0])
    if got != AMENDMENT4[1]:
        raise RuntimeError(f"amendment 4 changed: sha256 {got} != {AMENDMENT4[1]}")
    return yaml.safe_load((ROOT / AMENDMENT4[0]).read_text())


def load_amendment3() -> Dict:
    got = sha256_file(ROOT / AMENDMENT3[0])
    if got != AMENDMENT3[1]:
        raise RuntimeError(f"amendment 3 changed: sha256 {got} != {AMENDMENT3[1]}")
    return yaml.safe_load((ROOT / AMENDMENT3[0]).read_text())
FAMILY_SPECS = {  # name -> (injective, period)
    "monoalphabetic": (True, 1),
    "homophonic": (False, 1),
    "periodic_p2": (True, 2),
    "periodic_p3": (True, 3),
}


# ---------------------------------------------------------------- frozen inputs

# Dated amendments (PREREGISTRATION.md section 13): (file, sha256). Each file holds an `overrides`
# mapping that is deep-merged over the frozen parameters, in order.
AMENDMENTS: List[Tuple[str, str]] = [
    ("configs/prereg/phase5_amendment1.yaml", "679a921db28da0f854a156cb53062b48ab356fef9c735ed0095baa8c2142e995"),
    ("configs/prereg/phase5_amendment2.yaml", "5009115bd73465d5b00106605eb89320897d2461739647eec7d4a8171a02b9cc"),
]


def _merge(base: Dict, over: Dict) -> Dict:
    out = dict(base)
    for k, v in over.items():
        out[k] = _merge(out[k], v) if isinstance(v, dict) and isinstance(out.get(k), dict) else v
    return out


def load_prereg(apply_amendments: bool = True) -> Dict:
    h = sha256_file(PREREG_FILE)
    if h != PREREG_SHA256:
        raise RuntimeError(f"frozen preregistration file changed: sha256 {h} != {PREREG_SHA256}")
    pr = yaml.safe_load(PREREG_FILE.read_text())
    pr["amendments_applied"] = []
    if apply_amendments:
        for rel, want in AMENDMENTS:
            got = sha256_file(ROOT / rel)
            if got != want:
                raise RuntimeError(f"amendment {rel} changed: sha256 {got} != {want}")
            pr = _merge(pr, yaml.safe_load((ROOT / rel).read_text())["overrides"])
            pr["amendments_applied"].append({"file": rel, "sha256": want})
    return pr


def verify_model(pr: Dict) -> str:
    """Check the scoring model file against its recorded sha256: `scoring.model_sha256` if set (amendment 1),
    else the Phase 2 value in `scoring.model_sha256_from`."""
    want = pr["scoring"].get("model_sha256") or json.loads(
        (ROOT / pr["scoring"]["model_sha256_from"]).read_text())["result"]["model_sha256"]
    got = sha256_file(ROOT / pr["scoring"]["model_file"])
    if got != want:
        raise RuntimeError(f"language model hash {got} != {want}")
    return got


def load_variants(pr: Dict, cipher: str) -> Dict[str, List[str]]:
    t = json.loads((ROOT / pr["targets"][cipher]["transcription_file"]).read_text())
    byid = {v["variant_id"]: v for v in t["variants"]}
    return {vid: list(byid[vid][pr["targets"]["sequence_field"]]) for vid in pr["targets"][cipher]["variants"]}


def to_ids(seq: Sequence) -> np.ndarray:
    index: Dict = {}
    return np.array([index.setdefault(s, len(index)) for s in seq], dtype=np.int64)


def refuse_on_ci(what: str) -> None:
    """Target solves must never run on public CI: runner logs and artifacts of a public repository are public."""
    import os

    if os.environ.get("CI") or os.environ.get("GITHUB_ACTIONS"):
        raise RuntimeError(f"{what} produces target output and must not run on CI (PREREGISTRATION.md section 12, amendment 1)")


# ---------------------------------------------------------------- families and solving

def family_transform(ids: np.ndarray, family: str) -> Tuple[np.ndarray, np.ndarray | None]:
    """Symbol ids for the family's key and the injectivity class of each key symbol.

    Periodic families: the key symbol is (glyph, position mod p); each class r has its own alphabet.
    """
    inj, p = FAMILY_SPECS[family]
    pairs = [(int(g), i % p) for i, g in enumerate(ids)]
    index: Dict = {}
    new = np.array([index.setdefault(x, len(index)) for x in pairs], dtype=np.int64)
    cls = np.empty(len(index), dtype=np.int64)
    for (g, r), k in index.items():
        cls[k] = r
    return new, (cls if inj else None)


def solver_settings(pr: Dict, cipher: str) -> Dict:
    """Solver settings for a cipher: the frozen `solver` block, overridden by `solver_by_cipher`
    (introduced by amendment 1) where present."""
    st = dict(pr["solver"])
    st.update(pr.get("solver_by_cipher", {}).get(cipher, {}))
    return st


@functools.lru_cache(maxsize=2)
def get_lm(path: str) -> NgramLM:
    return NgramLM.load(path)


def solve(ids: np.ndarray, family: str, lm: NgramLM, rng: np.random.Generator, restarts: int, sweeps: int,
          tau_start: float, tau_end: float, implementation: str = "sequential"):
    """Run the preregistered solver; returns the list of restart results (scores are total log10).

    implementation: "sequential" (Phase 2 sampler, as preregistered) or "batched" (same algorithm,
    restarts in lockstep; see solver.gibbs_anneal_batched)."""
    new, cls = family_transform(ids, family)
    N = len(ids)
    fn = gibbs_anneal_batched if implementation == "batched" else gibbs_anneal
    return fn(new, lm, rng, restarts, sweeps, tau_start * N, tau_end * N, sym_class=cls)


# ---------------------------------------------------------------- word coverage (descriptive)

@functools.lru_cache(maxsize=1)
def training_words(zip_path: str, min_len: int = 3) -> frozenset:
    words = set()
    with zipfile.ZipFile(zip_path) as z:
        for name in z.namelist():
            fid = name.rsplit("/", 1)[-1]
            if not re.fullmatch(r"c[a-r]\d\d", fid) or fid.endswith("0"):
                continue
            for tok in z.read(name).decode("latin-1").split():
                w = letters_only(tok.rsplit("/", 1)[0])
                if len(w) >= min_len:
                    words.add(w)
    return frozenset(words)


def word_coverage(text: str, words: frozenset, max_len: int = 20) -> float:
    """Share of letters covered by greedy left-to-right longest match of known words."""
    i, cov, n = 0, 0, len(text)
    while i < n:
        for L in range(min(max_len, n - i), 2, -1):
            if text[i:i + L] in words:
                cov += L
                i += L
                break
        else:
            i += 1
    return cov / n if n else 0.0


# ---------------------------------------------------------------- held-out English sources

@functools.lru_cache(maxsize=1)
def heldout_sources(zip_path: str) -> Dict:
    texts = brown_letters(Path(zip_path))
    running = "".join(v for k, v in sorted(texts.items()) if k.endswith("0"))
    words: List[str] = []
    names: List[str] = []
    with zipfile.ZipFile(zip_path) as z:
        for name in sorted(z.namelist()):
            fid = name.rsplit("/", 1)[-1]
            if not re.fullmatch(r"c[a-r]\d0", fid):
                continue
            for tok in z.read(name).decode("latin-1").split():
                w, _, tag = tok.rpartition("/")
                lw = letters_only(w)
                if lw:
                    words.append(lw)
                if tag.startswith("np") and w.isalpha():
                    names.append(w.upper())
    return {"running": running, "words": words, "names": names}


def draw_plaintext(src: Dict, N: int, rng: np.random.Generator, kind: str) -> str:
    if kind == "running_text":
        s = int(rng.integers(0, len(src["running"]) - N + 1))
        return src["running"][s:s + N]
    if kind == "phrase":
        words = src["words"]
        while True:
            i = int(rng.integers(0, len(words)))
            out = ""
            while len(out) < N and i < len(words):
                out += words[i]
                i += 1
            if len(out) == N:
                return out
    if kind == "names":
        names = src["names"]
        while True:  # interpretation of "overshoot: redraw": restart the concatenation
            out = ""
            while len(out) < N:
                out += names[int(rng.integers(0, len(names)))]
            if len(out) == N:
                return out
    raise ValueError(kind)


def encipher(pt: str, family: str, rng: np.random.Generator, freq: np.ndarray, K_range: Tuple[int, int]) -> np.ndarray:
    x = np.frombuffer(pt.encode("ascii"), dtype=np.uint8).astype(np.int64) - 65
    if family == "homophonic":
        K = int(rng.integers(K_range[0], K_range[1] + 1))
        k = np.maximum(1, np.round(K * freq)).astype(np.int64)
        base = np.r_[0, np.cumsum(k)[:-1]]
        return base[x] + (rng.random(len(x)) * k[x]).astype(np.int64)
    inj, p = FAMILY_SPECS[family]
    perms = np.stack([rng.permutation(A) for _ in range(p)])
    r = np.arange(len(x)) % p
    return r * A + perms[r, x]



def ledger_params(pr: Dict, cipher: str, vid: str, fam: str) -> Dict:
    """Ledger parameters for a Phase 5 solve of a target configuration (method x parameters x transcription).
    Correction of 2026-12-21 (Phase 8 finding R-06): the transcription variant is part of the configuration. The
    cipher's canonical (first) variant keeps the original key, so rows logged before the fix keep counting once."""
    params = {"family": fam, "solver": solver_settings(pr, cipher), "prereg_sha256": PREREG_SHA256,
              "amendments": [a["sha256"] for a in pr["amendments_applied"]]}
    if vid != pr["targets"][cipher]["variants"][0]:
        params["transcription_variant"] = vid
    return params

# ---------------------------------------------------------------- control replicates

@functools.lru_cache(maxsize=1)
def zodiac_windows_source() -> Dict[str, str]:
    kv = ROOT / "sources" / "published" / "doranchak-zodiac-cipher-key-visualizer"
    return {"Z408": read_grid(kv / "z408.txt")[:390], "Z340": read_grid(kv / "z340.txt")}


def make_control(family: str, variant_seq: Sequence, configs: List[str], rng: np.random.Generator, ctx: Dict) -> Dict:
    """One control replicate matched to a variant (length N, distinct S). Returns ids and provenance."""
    ids = to_ids(variant_seq)
    N, S = len(ids), int(ids.max()) + 1
    if family == "C1_uniform":
        return {"ids": rng.integers(0, S, N)}
    if family == C1M:  # amendment 3: length N, exactly S distinct symbols, extra symbols uniform, positions shuffled
        x = np.concatenate([np.arange(S), rng.integers(0, S, N - S)])
        return {"ids": rng.permutation(x)}
    if family == "C2_profile":
        return {"ids": rng.permutation(ids)}
    if family == "C3_english":
        fam = configs[int(rng.integers(0, len(configs)))]
        kinds = list(ctx["c3_sources"])
        tries = 0
        while True:
            tries += 1
            kind = kinds[int(rng.integers(0, len(kinds)))]
            pt = draw_plaintext(ctx["src"], N, rng, kind)
            ct = encipher(pt, fam, rng, ctx["freq"], ctx["K_range"])
            if len(np.unique(ct)) == S:
                return {"ids": ct, "plaintext": pt, "source": kind, "encipher_family": fam, "tries": tries}
    if family == "C4_zodiac_windows":
        zw = zodiac_windows_source()
        name = ["Z408", "Z340"][int(rng.integers(0, 2))]  # interpretation: each control cipher with probability 1/2
        s = int(rng.integers(0, len(zw[name]) - N + 1))
        return {"ids": np.array([ord(c) for c in zw[name][s:s + N]]), "source": f"{name}@{s + 1}"}
    raise ValueError(family)


# ---------------------------------------------------------------- statistics

def standardise(s: np.ndarray, ref: np.ndarray) -> np.ndarray:
    sd = ref.std(ddof=1)
    return (s - ref.mean()) / sd


def tmax(s_by_config: Dict[str, np.ndarray], ref_by_config: Dict[str, np.ndarray]) -> np.ndarray:
    """T = max over configurations of z, with z standardised against the reference replicates."""
    return np.max(np.stack([standardise(np.asarray(s_by_config[c], float), np.asarray(ref_by_config[c], float))
                            for c in ref_by_config]), axis=0)


def empirical_p(t: float, null: np.ndarray) -> float:
    return (1 + int(np.sum(null >= t))) / (len(null) + 1)


def loo_p(null: np.ndarray, values: np.ndarray, exclude_self: bool) -> np.ndarray:
    """p of each value against `null`; if exclude_self, values are the null itself (leave one out)."""
    srt = np.sort(null)
    ge = len(srt) - np.searchsorted(srt, values, side="left")
    if exclude_self:
        return ge / len(null)  # (1 + (ge - 1)) / ((n - 1) + 1)
    return (1 + ge) / (len(null) + 1)


# ---------------------------------------------------------------- worker

def control_context(pr: Dict) -> Dict:
    zip_path = str(ROOT / "corpora" / "brown_raw" / "brown.zip")
    freq_d = json.loads((ROOT / pr["scoring"]["model_sha256_from"]).read_text())["result"]["train_letter_freq"]
    return {"zip": zip_path, "freq": np.array([freq_d[chr(65 + i)] for i in range(A)]),
            "K_range": (26, 100), "c3_sources": list(pr["controls"]["C3_english"]["plaintext_sources"])}


def run_replicates(task: Dict) -> Dict:
    """Generate and solve control replicates (one variant, a list of replicate indices).

    Each replicate has its own generator seeded by (seed, variant index, replicate index), so
    results do not depend on how replicates are split across workers.
    """
    import time

    t0 = time.process_time()
    pr = task["prereg"]
    ctx = dict(task["ctx"])
    ctx["src"] = heldout_sources(ctx["zip"])
    lm = get_lm(str(ROOT / pr["scoring"]["model_file"]))
    words = training_words(ctx["zip"])
    sv = pr["solver"]
    configs = task["configs"]
    gen_configs = task.get("gen_configs", configs)
    out = {"index": [], "s": {c: [] for c in configs}, "cov": {c: [] for c in configs},
           "pt": {c: [] for c in configs}, "meta": []}
    for r in task["replicates"]:
        rng = np.random.default_rng([task["seed"], task["variant_index"], r])
        rep = make_control(task["family"], task["variant_seq"], gen_configs, rng, ctx)
        ids = to_ids(rep["ids"])
        N = len(ids)
        for c in configs:
            st = solver_settings(pr, task["cipher"]) if task.get("cipher") else sv
            res = solve(ids, c, lm, rng, st["restarts"], st["sweeps"], st["tau_start_per_letter"],
                        st["tau_end_per_letter"], implementation=st.get("implementation", "sequential"))
            b = max(res, key=lambda x: x.score)
            out["s"][c].append(b.score / N)
            out["cov"][c].append(word_coverage(b.plaintext, words))
            out["pt"][c].append(b.plaintext)
        m = {k: v for k, v in rep.items() if k != "ids"}
        if "plaintext" in m:
            m["truth_score_per_letter"] = lm.score_str(m["plaintext"]) / N
        out["meta"].append(m)
        out["index"].append(r)
    out["cpu_seconds"] = time.process_time() - t0
    return out
