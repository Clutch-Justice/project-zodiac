"""Phase 4 feasibility checks for the preregistered control design (controls only; no target data)."""
from __future__ import annotations

import re
import sys
import time
import zipfile
from pathlib import Path

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))
from zodiac.lm import NgramLM, brown_letters  # noqa: E402
from zodiac.runmeta import ROOT, Run, load_config, parse_args  # noqa: E402
from zodiac.solver import gibbs_anneal  # noqa: E402
import json  # noqa: E402


def main() -> None:
    args = parse_args()
    cfg = load_config(args.config)
    with Run("phase4_feasibility", args, cfg) as run:
        rng = np.random.default_rng(args.seed)
        texts = brown_letters(str(ROOT / cfg["brown_zip"]))
        held = "".join(v for k, v in sorted(texts.items()) if k.endswith("0"))
        freq = json.loads((ROOT / cfg["corpus_result"]).read_text())["result"]["train_letter_freq"]
        p = np.array([freq[chr(65 + i)] for i in range(26)])

        # proper nouns (tag np*, alphabetic) in the whole corpus and in the held-out split
        z = zipfile.ZipFile(ROOT / cfg["brown_zip"])
        allnp, heldnp = [], []
        for n in z.namelist():
            m = re.fullmatch(r".*/(c[a-r]\d\d)", n)
            if not m:
                continue
            for t in z.read(n).decode("latin-1").split():
                w, _, tag = t.rpartition("/")
                if tag.startswith("np") and w.isalpha():
                    allnp.append(w.upper())
                    if m.group(1).endswith("0"):
                        heldnp.append(w.upper())
        run.result["proper_nouns"] = {"tokens_all": len(allnp), "distinct_all": len(set(allnp)),
                                      "tokens_heldout": len(heldnp), "distinct_heldout": len(set(heldnp))}

        lo, hi = cfg["homophonic_K_range"]
        acc = {}
        for N, S in cfg["targets_NS"]:
            am = ah = 0
            ap = {q: 0 for q in cfg["periodic_periods"]}
            D = cfg["acceptance_draws"]
            for _ in range(D):
                s0 = int(rng.integers(0, len(held) - N))
                w = held[s0:s0 + N]
                am += len(set(w)) == S
                K = int(rng.integers(max(S, lo), hi + 1))
                k = np.maximum(1, np.round(K * p)).astype(int)
                base = np.r_[0, np.cumsum(k)[:-1]]
                ct = [int(base[ord(c) - 65] + rng.integers(k[ord(c) - 65])) for c in w]
                ah += len(set(ct)) == S
                for q in ap:  # independent injective alphabet per class: distinct = sum of distinct letters per class
                    ap[q] += sum(len(set(w[r::q])) for r in range(q)) == S
            acc[f"N{N}_S{S}"] = {"draws": D, "monoalphabetic_accept_rate": am / D, "homophonic_accept_rate": ah / D,
                                     **{f"periodic_p{q}_accept_rate": ap[q] / D for q in ap}}
        run.result["C3_acceptance_running_text"] = acc

        lm = NgramLM.load(str(ROOT / cfg["lm_model"]))
        timing = {}
        for N, S in [(13, 8), (32, 29)]:
            t = time.process_time()
            for _ in range(cfg["timing_solves"]):
                ids = np.unique(rng.integers(0, S, N), return_inverse=True)[1]
                gibbs_anneal(ids, lm, rng, cfg["timing_restarts"], cfg["timing_sweeps"],
                             cfg["tau_start_per_letter"] * N, cfg["tau_end_per_letter"] * N)
            timing[f"N{N}"] = {"cpu_seconds_per_solve": (time.process_time() - t) / cfg["timing_solves"],
                               "input": "uniform random symbol sequence"}
        run.result["solver_timing"] = timing


if __name__ == "__main__":
    main()
