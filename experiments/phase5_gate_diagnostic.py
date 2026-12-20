"""Amendment 1 diagnostic (controls only): solver gate rate as a function of restarts and sweeps.

The preregistered gate failed (results/phase5/solver_gate.json). PREREGISTRATION.md section 11 prescribes
raising sweeps; this measures candidate settings on FRESH monoalphabetic C3 controls (new seed, not the
gate's replicates) for every injective configuration's hardest case and for homophonic, and their CPU cost.
"""
from __future__ import annotations

import sys
import time
from pathlib import Path

import numpy as np
from joblib import Parallel, delayed

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))
from zodiac import phase5 as P  # noqa: E402
from zodiac.runmeta import ROOT, Run, load_config, parse_args  # noqa: E402


def one(task):
    pr, ctx = task["prereg"], dict(task["ctx"])
    ctx["src"] = P.heldout_sources(ctx["zip"])
    lm = P.get_lm(str(ROOT / pr["scoring"]["model_file"]))
    sv = pr["solver"]
    out = []
    for r in task["replicates"]:
        rng = np.random.default_rng([task["seed"], r])
        rep = P.make_control("C3_english", task["seq"], [task["family"]], rng, ctx)
        ids = P.to_ids(rep["ids"])
        N = len(ids)
        truth = lm.score_str(rep["plaintext"])
        row = {}
        for g in task["grid"]:
            R, W = g[0], g[1]
            ts = g[2] if len(g) > 2 else sv["tau_start_per_letter"]
            t0 = time.process_time()
            res = P.solve(ids, task["family"], lm, np.random.default_rng([task["seed"], r, R, W]), R, W,
                          ts, sv["tau_end_per_letter"], implementation=task["impl"])
            best = max(x.score for x in res)
            row[f"R{R}_W{W}" + (f"_tau{ts}" if len(g) > 2 else "")] = (best >= truth - 1e-9, time.process_time() - t0)
        out.append(row)
    return out


def main():
    args = parse_args()
    cfg = load_config(args.config)
    pr = P.load_prereg()
    with Run("phase5_gate_diagnostic", args, cfg) as run:
        ctx = P.control_context(pr)
        grid = [tuple(g) for g in cfg["grid"]]
        run.result["note"] = cfg.get("note", "")
        res = {}
        for case in cfg["cases"]:
            seq = P.load_variants(pr, case["cipher"])[case["variant"]]
            tasks = [{"prereg": pr, "ctx": ctx, "seq": seq, "family": case["family"], "grid": grid,
                      "impl": cfg.get("implementation", "sequential"),
                      "seed": args.seed + case["seed_offset"], "replicates": list(range(i, cfg["replicates"], 10))}
                     for i in range(10)]
            rows = [x for o in Parallel(n_jobs=pr["budget"]["n_jobs"])(delayed(one)(t) for t in tasks) for x in o]
            res[f"{case['variant']}|{case['family']}"] = {
                k: {"best_ge_truth_rate": float(np.mean([r[k][0] for r in rows])),
                    "cpu_seconds_per_solve": float(np.mean([r[k][1] for r in rows]))} for k in rows[0]}
        run.result["cases"] = res


if __name__ == "__main__":
    main()
