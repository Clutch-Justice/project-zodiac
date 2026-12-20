"""Phase 5 structural tests S1 (H-001, Z13) and S2 (H-003, Z32), PREREGISTRATION.md section 10.

Statistic: number of equal-symbol pairs, sum over equality classes of C(c, 2). Simulations encipher
held-out Brown running-text windows of the variant's length under each model. Only the target's
repeat profile is used (no solving). One ledger row per test.

Interpretation fixed in this script before running (not stated in the preregistration): letters with no
homophone in the source cipher's key (Z408: J, Q, Z; Z340: J, K, Q, X, Z) get one homophone.
"""
from __future__ import annotations

import json
import sys
from pathlib import Path

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))
from zodiac import ledger  # noqa: E402
from zodiac import phase5 as P  # noqa: E402
from zodiac.runmeta import ROOT, Run, config_hash, git_commit, load_config, now_iso, parse_args  # noqa: E402


def pairs_from_profile(profile):
    return int(sum(c * (c - 1) // 2 for c in profile))


def pairs(sym: np.ndarray) -> int:
    _, c = np.unique(sym, return_counts=True)
    return int((c * (c - 1) // 2).sum())


def simulate(model: str, windows: np.ndarray, counts: np.ndarray, rng: np.random.Generator) -> np.ndarray:
    """windows: (M, N) letter codes. Returns equal-symbol pair counts under the model."""
    M, N = windows.shape
    out = np.empty(M, dtype=np.int64)
    base = np.r_[0, np.cumsum(counts)[:-1]]
    for i in range(M):
        x = windows[i]
        if model == "mono":
            sym = x
        elif model.endswith("_random"):
            sym = base[x] + (rng.random(N) * counts[x]).astype(np.int64)
        else:  # strict rotation per letter, random starting point per letter
            start = (rng.random(26) * counts).astype(np.int64)
            seen = np.zeros(26, dtype=np.int64)
            sym = np.empty(N, dtype=np.int64)
            for j, L in enumerate(x):
                sym[j] = base[L] + (start[L] + seen[L]) % counts[L]
                seen[L] += 1
        out[i] = pairs(sym)
    return out


def main() -> None:
    args = parse_args()
    cfg = load_config(args.config)
    pr = P.load_prereg()
    with Run("phase5_structural", args, cfg) as run:
        habits = json.loads((ROOT / cfg["habits_result"]).read_text())["result"]
        counts = {c: np.array([max(1, habits[c]["homophones_per_letter"].get(chr(65 + i), 0)) for i in range(26)])
                  for c in ["Z408", "Z340"]}
        run.result["homophone_counts_used"] = {c: v.tolist() for c, v in counts.items()}
        src = P.heldout_sources(str(ROOT / "corpora" / "brown_raw" / "brown.zip"))["running"]
        code = np.frombuffer(src.encode("ascii"), dtype=np.uint8).astype(np.int64) - 65
        rows, git = [], git_commit()
        for ti, test in enumerate(["S1", "S2"]):
            spec = pr["structural_tests"][test]
            cipher = spec["cipher"]
            t = json.loads((ROOT / pr["targets"][cipher]["transcription_file"]).read_text())
            prof = {v["variant_id"]: v["profile"] for v in t["variants"]}
            res = {}
            for vi, vid in enumerate(pr["targets"][cipher]["variants"]):
                rng = np.random.default_rng([args.seed, ti, vi])
                N = int(sum(prof[vid]))
                E_t = pairs_from_profile(prof[vid])
                starts = rng.integers(0, len(code) - N + 1, spec["simulations"])
                windows = code[starts[:, None] + np.arange(N)[None, :]]
                r = {"N": N, "E_target": E_t, "models": {}}
                for model in spec["models"]:
                    cnt = counts["Z408"] if model.startswith("z408") else counts["Z340"]
                    sim = simulate(model, windows, cnt, rng)
                    p = float(np.mean(sim >= E_t)) if test == "S1" else float(np.mean(sim <= E_t))
                    r["models"][model] = {"p": p, "direction": ">=" if test == "S1" else "<=",
                                          "sim_mean": float(sim.mean()), "sim_quantiles_5_50_95": np.percentile(sim, [5, 50, 95]).tolist()}
                res[vid] = r
            if test == "S1":
                canon = res["Z13.canonical"]["models"]
                c1 = canon["z408_cycled"]["p"] >= 0.05
                c2 = all(res[v]["models"]["mono"]["p"] < 0.01 for v in res)
                verdict = {"criterion_cycled_p_ge_0.05_canonical": c1, "criterion_mono_p_lt_0.01_all_variants": c2,
                           "H001_falsified": bool(c1 or c2)}
            else:
                canon = res["Z32.canonical"]["models"]
                c = all(canon[m]["p"] < 0.01 for m in spec["models"])
                verdict = {"criterion_all_models_p_lt_0.01_canonical": c, "H003_falsified": bool(c)}
            run.result[test] = {"hypothesis": spec["hypothesis"], "variants": res, "verdict": verdict}
            rows.append({"trial_id": f"P5-{test}", "timestamp": now_iso(), "phase": "5", "cipher": cipher,
                         "method": f"prereg_{test}_equal_pairs", "parameters_hash": config_hash(spec)[:16],
                         "transcription_variant": "all frozen variants", "corpus": "brown_heldout_running_text",
                         "seed": args.seed, "git_commit": git["commit"], "result_file": cfg["output"], "status": "complete"})
        ledger.append(rows)
        run.result["ledger_rows_appended"] = [r["trial_id"] for r in rows]


if __name__ == "__main__":
    main()
