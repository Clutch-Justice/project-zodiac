"""Plan the GitHub Actions matrix for the Phase 5 control solves and estimate wall-clock time.

Input: the runner benchmark (results/phase5/benchmark_actions.json). For each option, each matrix job is one
slice of one (cipher, control family, variant). Its expected duration is
    replicates in slice x sum over configurations of (CPU seconds per solve) / workers x safety factor.
Slices are sized so the expected duration stays under max_job_hours (the hard limit per job is 6 hours).
Wall-clock time is simulated by assigning jobs, in matrix order, to the first free of `concurrency` slots,
adding a fixed setup time per job. Decision rule from the principal investigator (2026-12-20): use option2
if its estimated wall-clock time is under 48 hours, otherwise option1.
"""
from __future__ import annotations

import heapq
import json
import math
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))
from zodiac import phase5 as P  # noqa: E402
from zodiac.runmeta import ROOT, Run, load_config, parse_args  # noqa: E402


def makespan(durations, slots):
    heap = [0.0] * slots
    for d in durations:
        t = heapq.heappop(heap)
        heapq.heappush(heap, t + d)
    return max(heap)


def main() -> None:
    args = parse_args()
    cfg = load_config(args.config)
    pr = P.load_prereg(apply_amendments=False)
    with Run("phase5_actions_plan", args, cfg) as run:
        b = json.loads((ROOT / cfg["benchmark_result"]).read_text())
        cells = b["result"]["cells"]
        workers = b["result"]["n_jobs"]
        pilot = json.loads((ROOT / cfg["pilot_result"]).read_text())["result"] if cfg.get("pilot_result") else None
        run.result["cost_source"] = {cfg.get("pilot_option", ""): "pilot" if pilot else "benchmark"}
        run.result["benchmark"] = {"file": cfg["benchmark_result"], "commit": b["meta"]["git"]["commit"],
                                   "machine": b["result"]["machine"]}
        opts = {}
        for oname in b["config"]["options"]:
            jobs = []
            for cipher in ["Z13", "Z32"]:
                n = pr["replicates_per_family"][cipher]
                for vid in pr["targets"][cipher]["variants"]:
                    per_rep_bench = sum(cells[f"{oname}|{cipher}|{vid}|{c}"]["cpu_seconds_per_solve_mean"]
                                        for c in pr["configurations"][cipher])
                    for fam in P.CONTROL_FAMILIES:
                        if pilot and oname == cfg["pilot_option"]:
                            # measured on a runner with the amended settings, all per-replicate work included
                            per_rep = pilot["projection"][f"{cipher}|{fam}"]["cpu_seconds_per_replicate"]
                            factor = cfg["safety_factor"]
                        else:
                            per_rep = per_rep_bench
                            factor = cfg["safety_factor"] * cfg["family_cost_factor"].get(f"{cipher}|{fam}", 1.0)
                        hours = n * per_rep / workers * factor / 3600
                        parts = max(1, math.ceil(hours / cfg["max_job_hours"]))
                        for part in range(parts):
                            jobs.append({"cipher": cipher, "family": fam, "variant": vid, "part": part, "parts": parts,
                                         "expected_hours": round(hours / parts, 3)})
            durs = [j["expected_hours"] + cfg["setup_hours_per_job"] for j in jobs]
            span = makespan(durs, cfg["concurrency"])
            cpu = sum(j["expected_hours"] for j in jobs) * workers
            opts[oname] = {"jobs": len(jobs), "fits_matrix_limit": len(jobs) <= cfg["matrix_limit"],
                           "estimated_wall_hours": round(span, 2), "estimated_runner_cpu_hours": round(cpu, 1),
                           "longest_job_hours": round(max(j["expected_hours"] for j in jobs), 2), "matrix": jobs}
        run.result["options"] = {k: {kk: vv for kk, vv in v.items() if kk != "matrix"} for k, v in opts.items()}
        chosen = "option2" if opts["option2"]["estimated_wall_hours"] < cfg["option2_if_under_hours"] else "option1"
        run.result["chosen"] = chosen
        run.result["rule"] = f"option2 if estimated wall-clock < {cfg['option2_if_under_hours']} h, else option1"
        for oname, o in opts.items():
            (ROOT / cfg["matrix_dir"] / f"actions_matrix_{oname}.json").write_text(
                json.dumps({"include": o["matrix"]}, indent=1) + "\n")


if __name__ == "__main__":
    main()
