"""Amendment 4, step 2: POWER GATE (configs/prereg/amendment4_radians.yaml). Controls and synthetic positives only;
no Z32 sequence is solved. Modes: chunk | merge.

chunk: one slice of one (configuration, kind), kind = positive | null.
  positive: a synthetic plaintext of Z32's length from held-out Brown text (A1: RADIANS written over a random
            position, the corpus having no occurrence; A2: a held-out window containing the word INCHES, PI decision
            2026-12-21; A3: digits kept, at least one digit), enciphered with a random homophonic key and redrawn
            until it has exactly the canonical variant's distinct-symbol count.
  null:     a C1m_surjective replicate (amendment 3) matched to the canonical variant.
  Both are solved with the configuration under test; the statistic is the Phase 5 per-configuration score s
  (best log10 score per symbol; standardisation is monotone, so comparisons with the null maximum are unchanged).
merge: checks that every replicate is present exactly once and that all chunks share one clean commit, seed and
  model hashes; then, per configuration, power proxy = share of positives with s > max(null s). Proxy < 0.50 means
  UNTESTABLE AT THIS LENGTH and the configuration is not run against Z32.

Every replicate has its own generator seeded by (seed, configuration index, kind index, replicate index), so
results do not depend on the split into jobs.
"""
from __future__ import annotations

import argparse
import json
import sys
import time
from pathlib import Path

import numpy as np
from joblib import Parallel, delayed

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))
from zodiac import amend4 as A4  # noqa: E402
from zodiac import phase5 as P  # noqa: E402
from zodiac.runmeta import ROOT, RESULTS, Run, load_config  # noqa: E402

KINDS = ["positive", "null"]
CHUNK_DIR = RESULTS / "amendment4" / "power_chunks"


def parse():
    p = argparse.ArgumentParser()
    p.add_argument("--seed", type=int, required=True)
    p.add_argument("--config", type=Path, required=True)
    p.add_argument("--configuration")
    p.add_argument("--kind", choices=KINDS)
    p.add_argument("--part", type=int, default=0)
    p.add_argument("--parts", type=int, default=1)
    p.add_argument("--n-jobs", type=int, default=4)
    p.add_argument("--replicates", type=int, help="override the replicate count (local tests only)")
    p.add_argument("--chunk-dir", type=Path, default=CHUNK_DIR)
    return p.parse_args()


def model_files(pr):
    return {"letters26": str(ROOT / pr["scoring"]["model_file"]), "letters_digits36": str(A4.MODEL36_FILE)}


def solve_task(t):
    t0 = time.process_time()
    pr = P.load_prereg()
    st = P.solver_settings(pr, "Z32")
    name = t["configuration"]
    alpha = A4.CONFIGS[name]["alphabet"]
    lm = A4.get_model(alpha, t["model_file"])
    freq = A4.train_freq(alpha)
    ci, ki = list(A4.CONFIGS).index(name), KINDS.index(t["kind"])
    rows = []
    for r in t["replicates"]:
        rng = np.random.default_rng([t["seed"], ci, ki, r])
        if t["kind"] == "positive":
            src = t["crib_source"].get(name, "insert")
            d = A4.matched_positive(name, t["N"], t["S"], rng, freq, tuple(t["K_range"]), src)
            ids = d["ids"]
            meta = {"truth": t_score(lm, d["plaintext"], t["N"]), "crib_position": d["crib_position"],
                    "source": d["source"], "tries": d["tries"]}
        else:
            ids = P.to_ids(P.make_control(P.C1M, t["variant_seq"], [], rng, {})["ids"])
            meta = {}
        feasible = len(A4.crib_positions(ids, lm.encode(A4.CONFIGS[name]["crib"]))) if A4.CONFIGS[name]["crib"] else None
        sol = A4.solve_config(ids, name, lm, rng, st)
        row = {"r": r, "s": sol["s"], "pos": sol["pos"], "feasible_positions": feasible, **meta}
        if t["kind"] == "positive":
            row["ge_truth"] = bool(sol["s"] >= meta["truth"] - 1e-9)
            row["exact"] = sol["pt"] == d["plaintext"]
        rows.append(row)
    return {"rows": rows, "cpu": time.process_time() - t0}


def t_score(lm, pt, N):
    return lm.score_str(pt) / N


def chunk(run, cfg, args):
    pr = P.load_prereg()
    P.verify_model(pr)
    A4.verify_model36(cfg["model36_sha256"])
    vid = pr["targets"]["Z32"]["variants"][0]
    vseq = P.load_variants(pr, "Z32")[vid]  # length and distinct-symbol count only (C1m and matching)
    ids = P.to_ids(vseq)
    N, S = len(ids), int(ids.max()) + 1
    n = args.replicates or cfg["replicates"][args.kind]
    lo, hi = args.part * n // args.parts, (args.part + 1) * n // args.parts
    idx = list(range(lo, hi))
    tasks = [{"configuration": args.configuration, "kind": args.kind, "seed": args.seed, "N": N, "S": S,
              "K_range": cfg["K_range"], "crib_source": cfg["crib_source"], "variant_seq": vseq,
              "model_file": model_files(pr)[A4.CONFIGS[args.configuration]["alphabet"]],
              "replicates": idx[i:i + cfg["task_size"]]} for i in range(0, len(idx), cfg["task_size"])]
    t0 = time.monotonic()
    outs = Parallel(n_jobs=args.n_jobs)(delayed(solve_task)(t) for t in tasks)
    R = run.result
    R.update({"configuration": args.configuration, "kind": args.kind, "part": args.part, "parts": args.parts,
              "replicates_total": n, "replicate_range": [lo, hi], "matched_to": {"variant": vid, "N": N, "S": S},
              "rows": [r for o in outs for r in o["rows"]], "cpu_seconds": float(sum(o["cpu"] for o in outs)),
              "wall_seconds_solving": time.monotonic() - t0, "n_jobs": args.n_jobs,
              "model_sha256": {"letters26": pr["scoring"]["model_sha256"], "letters_digits36": cfg["model36_sha256"]},
              "solver_settings": P.solver_settings(pr, "Z32")})


def merge(run, cfg, args):
    files = sorted(args.chunk_dir.glob("*.json"))
    seen, problems, commits, seeds = {}, [], set(), set()
    cpu = {}
    for f in files:
        d = json.loads(f.read_text())
        m, r = d["meta"], d["result"]
        commits.add(m["git"]["commit"])
        seeds.add(m["seed"])
        if m["git"]["dirty"]:
            problems.append(f"{f.name}: dirty checkout")
        if m["status"] != "complete":
            problems.append(f"{f.name}: status {m['status']}")
        key = (r["configuration"], r["kind"])
        cpu[key] = cpu.get(key, 0.0) + r["cpu_seconds"]
        for row in r["rows"]:
            if row["r"] in seen.setdefault(key, {}):
                problems.append(f"{key} replicate {row['r']} duplicated")
            seen[key][row["r"]] = row
    if len(commits) > 1:
        problems.append(f"chunks from {len(commits)} commits")
    if seeds != {cfg["seed"]}:
        problems.append(f"seeds {sorted(seeds)} != {cfg['seed']}")
    out = {}
    for name in cfg["configurations"]:
        for kind in KINDS:
            want = set(range(cfg["replicates"][kind]))
            got = set(seen.get((name, kind), {}))
            if got != want:
                problems.append(f"{name}/{kind}: {len(want - got)} missing, {len(got - want)} unexpected")
        pos = [seen.get((name, "positive"), {})[i] for i in sorted(seen.get((name, "positive"), {}))]
        nul = [seen.get((name, "null"), {})[i] for i in sorted(seen.get((name, "null"), {}))]
        if not pos or not nul:
            continue
        ps, ns = np.array([x["s"] for x in pos]), np.array([x["s"] for x in nul])
        fin = ns[np.isfinite(ns)]
        null_max = float(fin.max()) if len(fin) else float("-inf")
        proxy = float(np.mean(ps > null_max))
        o = {"positives": len(ps), "nulls": len(ns), "null_max": null_max,
             "null_without_consistent_crib_position": int((~np.isfinite(ns)).sum()),
             "power_proxy": proxy, "threshold": cfg["power_threshold"],
             "verdict": "TESTABLE (passes power gate)" if proxy >= cfg["power_threshold"] else "UNTESTABLE AT THIS LENGTH",
             "positives_above_null_p99_9": float(np.mean(ps > np.quantile(fin, 0.999))) if len(fin) else None,
             "positives_above_null_p99": float(np.mean(ps > np.quantile(fin, 0.99))) if len(fin) else None,
             "positives_above_null_median": float(np.mean(ps > np.median(fin))) if len(fin) else None,
             "positive_s_quantiles": {q: float(np.quantile(ps, q)) for q in (0.1, 0.5, 0.9)},
             "null_s_quantiles": {q: float(np.quantile(fin, q)) for q in (0.1, 0.5, 0.9, 0.999)} if len(fin) else None,
             "positive_ge_truth_rate": float(np.mean([x["ge_truth"] for x in pos])),
             "positive_exact_recovery_rate": float(np.mean([x["exact"] for x in pos])),
             "distinct_positive_sources": len({x["source"] for x in pos}),
             "cpu_seconds": {k: cpu.get((name, k), 0.0) for k in KINDS},
             "cpu_seconds_per_solve": (cpu.get((name, "positive"), 0.0) + cpu.get((name, "null"), 0.0)) / (len(ps) + len(ns))}
        if A4.CONFIGS[name]["crib"]:
            o["positive_crib_position_recovery_rate"] = float(np.mean([x["pos"] == x["crib_position"] for x in pos]))
        out[name] = o
    R = run.result
    R["chunks"] = len(files)
    R["commit"] = sorted(commits)
    R["problems"] = problems
    R["complete"] = not problems
    R["by_configuration"] = out
    R["testable_configurations"] = [k for k, v in out.items() if v["power_proxy"] >= cfg["power_threshold"]] if not problems else []
    if problems:
        raise RuntimeError("; ".join(problems[:10]))


def main() -> None:
    args = parse()
    cfg = load_config(args.config)
    if cfg["mode"] == "merge":  # merge reads the run's settings from the chunk config
        cfg = {**load_config(ROOT / cfg["chunk_config"]), **cfg}
    A4.check_frozen()
    if cfg["mode"] == "chunk":
        if args.seed != cfg["seed"]:
            raise RuntimeError(f"seed {args.seed} != amendment 4 power-gate seed {cfg['seed']}")
        cfg = {**cfg, "configuration": args.configuration, "kind": args.kind, "part": args.part, "parts": args.parts,
               "n_jobs": args.n_jobs, "replicates_override": args.replicates}
        out = args.chunk_dir / f"{args.configuration}_{args.kind}_p{args.part}of{args.parts}.json"
    else:
        out = RESULTS / cfg["output"]
    with Run(f"amend4_step2_{cfg['mode']}", args, cfg, out_path=out) as run:
        run.result["amendment4_sha256"] = P.AMENDMENT4[1]
        (chunk if cfg["mode"] == "chunk" else merge)(run, cfg, args)


if __name__ == "__main__":
    main()
