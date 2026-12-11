"""Phase 2: calibrate the blind solver on held-out English (not on any Zodiac cipher)."""
from __future__ import annotations

import json
import sys
from pathlib import Path

import numpy as np
from joblib import Parallel, delayed

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))
from zodiac.blind import encipher, random_homophonic_key, solve_window  # noqa: E402
from zodiac.lm import brown_letters  # noqa: E402
from zodiac.runmeta import ROOT, Run, load_config, parse_args  # noqa: E402
from zodiac.stats import wilson_ci  # noqa: E402


def summarise(rows):
    n = len(rows)
    adequate = sum(r["best_ge_truth"] for r in rows)
    exact = sum(r["exact"] for r in rows)
    return {"n": n, "mean_char_accuracy": float(np.mean([r["char_accuracy"] for r in rows])),
            "median_char_accuracy": float(np.median([r["char_accuracy"] for r in rows])),
            "exact": exact, "exact_rate": exact / n, "exact_ci95": wilson_ci(exact, n),
            "search_adequate": adequate, "search_adequate_rate": adequate / n,
            "truth_rank1_rate": sum(r["truth_rank"] == 1 for r in rows) / n}


def main() -> None:
    args = parse_args()
    cfg = load_config(args.config)
    rng = np.random.default_rng(args.seed)
    with Run("phase2_solver_calibration", args, cfg) as run:
        R = run.result
        R["label"] = "OBSERVATION (held-out English, random homophonic keys; no Zodiac data)"
        cres = json.loads((ROOT / cfg["corpus_result"]).read_text())["result"]
        lm_path = str(ROOT / cres["model_file"])
        freq = [cres["train_letter_freq"][chr(65 + i)] for i in range(26)]
        k = random_homophonic_key(freq, cfg["n_symbols"])
        R["homophones_per_letter"] = {chr(65 + i): int(k[i]) for i in range(26)}
        texts = brown_letters(ROOT / cfg["corpus_file"])
        held = [v for kk, v in sorted(texts.items()) if kk.endswith("0")]
        lens = np.array([len(t) for t in held], dtype=float)
        jobs, meta = [], []
        for cname, c in cfg["classes"].items():
            for L in c["lengths"]:
                for w in range(c["windows_per_length"]):
                    t = held[rng.choice(len(held), p=lens / lens.sum())]
                    s = int(rng.integers(0, len(t) - L + 1))
                    pt = t[s:s + L]
                    ct = encipher(pt, k, rng)
                    for tau in cfg["tau_start_grid"]:
                        seed = int(rng.integers(0, 2**31))
                        jobs.append(delayed(solve_window)(ct, pt, lm_path, seed, c["restarts"], c["sweeps"], tau, cfg["tau_end"]))
                        meta.append((cname, L, tau))
        out = Parallel(n_jobs=cfg["n_jobs"])(jobs)
        R["by_class"] = {}
        for cname, c in cfg["classes"].items():
            R["by_class"][cname] = {"grid": {}}
            for tau in cfg["tau_start_grid"]:
                rows = [o for o, m in zip(out, meta) if m[0] == cname and m[2] == tau]
                g = {"all": summarise(rows)}
                for L in c["lengths"]:
                    g[str(L)] = summarise([o for o, m in zip(out, meta) if m[0] == cname and m[2] == tau and m[1] == L])
                R["by_class"][cname]["grid"][str(tau)] = g
            grid = R["by_class"][cname]["grid"]
            chosen = max(cfg["tau_start_grid"], key=lambda t: (grid[str(t)]["all"]["search_adequate_rate"],
                                                               grid[str(t)]["all"]["mean_char_accuracy"],
                                                               -cfg["tau_start_grid"].index(t)))
            R["by_class"][cname]["chosen_tau_start"] = chosen
            R["by_class"][cname]["samples"] = [
                {"L": m[1], "truth": o["truth"], "best": o["best_plaintext"], "acc": o["char_accuracy"]}
                for o, m in zip(out, meta) if m[0] == cname and m[2] == chosen][:12]


if __name__ == "__main__":
    main()
