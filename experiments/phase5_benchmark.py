"""Timing benchmark for candidate amendment-1 solver settings (controls only; no target is solved).

For each option, cipher, frozen variant and configuration, solves K C3 control replicates matched to the
variant, with the same worker count as the production jobs, and records CPU seconds per solve and wall
time. Run on the machine whose throughput is being estimated (GitHub Actions runner).
"""
from __future__ import annotations

import platform
import sys
import time
from pathlib import Path

import numpy as np
from joblib import Parallel, delayed

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))
from zodiac import phase5 as P  # noqa: E402
from zodiac.runmeta import ROOT, Run, load_config, parse_args  # noqa: E402


def work(t):
    pr, ctx = t["prereg"], dict(t["ctx"])
    ctx["src"] = P.heldout_sources(ctx["zip"])
    lm = P.get_lm(str(ROOT / pr["scoring"]["model_file"]))
    st = t["settings"]
    out = []
    for r in t["replicates"]:
        rng = np.random.default_rng([t["seed"], t["vi"], t["fi"], r])
        rep = P.make_control("C3_english", t["seq"], [t["fam"]], rng, ctx)
        ids = P.to_ids(rep["ids"])
        t0 = time.process_time()
        P.solve(ids, t["fam"], lm, rng, st["restarts"], st["sweeps"], st["tau_start_per_letter"],
                st["tau_end_per_letter"], implementation=st["implementation"])
        out.append(time.process_time() - t0)
    return t["key"], out


def main() -> None:
    args = parse_args()
    cfg = load_config(args.config)
    pr = P.load_prereg(apply_amendments=False)
    pr["scoring"] = {**pr["scoring"], **cfg["scoring_override"]}  # timing only; the model's last bits do not matter
    with Run("phase5_benchmark", args, cfg) as run:
        P.verify_model(pr)
        ctx = P.control_context(pr)
        tasks = []
        for oname, opt in cfg["options"].items():
            for cipher in ["Z13", "Z32"]:
                st = {**opt["base"], **opt[cipher]}
                for vi, (vid, seq) in enumerate(P.load_variants(pr, cipher).items()):
                    for fi, fam in enumerate(pr["configurations"][cipher]):
                        tasks.append({"prereg": pr, "ctx": ctx, "settings": st, "seq": seq, "fam": fam, "vi": vi, "fi": fi,
                                      "seed": args.seed, "replicates": list(range(cfg["solves_per_cell"])),
                                      "key": f"{oname}|{cipher}|{vid}|{fam}"})
        t0 = time.monotonic()
        outs = Parallel(n_jobs=cfg["n_jobs"])(delayed(work)(t) for t in tasks)
        wall = time.monotonic() - t0
        cells = {k: {"solves": len(v), "cpu_seconds_per_solve_mean": float(np.mean(v)),
                     "cpu_seconds_per_solve_max": float(np.max(v))} for k, v in outs}
        run.result["cells"] = cells
        run.result["n_jobs"] = cfg["n_jobs"]
        run.result["wall_seconds"] = wall
        run.result["cpu_seconds_total"] = float(sum(sum(v) for _, v in outs))
        run.result["machine"] = {"platform": platform.platform(), "machine": platform.machine(),
                                 "processor": platform.processor(), "cpu_count": __import__("os").cpu_count()}


if __name__ == "__main__":
    main()
