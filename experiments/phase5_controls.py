"""Phase 5 controls (PREREGISTRATION.md sections 9 and 11). Modes: gate | pilot | chunk | merge.

gate:   solver gate: C3 controls enciphered by each listed configuration, matched to that cipher's canonical
        variant, solved with that configuration; pass if best >= truth in at least the threshold share.
pilot:  pilot timing and C3 acceptance rates (controls only).
chunk:  one slice of one (cipher, control family, variant): replicates [part*n/parts, (part+1)*n/parts).
        Writes raw per-replicate outputs to <chunk_dir>/<cipher>_<family>_<variant>_p<part>of<parts>.json.
merge:  checks that every replicate of every variant is present exactly once, that all chunks come from one
        clean commit with the same seed, preregistration and amendments, then writes the per-(cipher, family)
        result file used by the analysis.

Reproducibility: every replicate has its own generator seeded by (family seed, variant index, replicate
index), where family seed = seeds.controls + index of (cipher, family). Results therefore do not depend on
how replicates are split into chunks or jobs, or on the number of worker processes.
No Z13/Z32 sequence is solved here; C2 permutes a variant's glyph sequence (its frequency profile).
"""
from __future__ import annotations

import argparse
import hashlib
import json
import sys
import time
from pathlib import Path

import numpy as np
from joblib import Parallel, delayed

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))
from zodiac import phase5 as P  # noqa: E402
from zodiac.runmeta import ROOT, RESULTS, Run, load_config  # noqa: E402

FAMILY_ORDER = [(c, f) for c in ["Z13", "Z32"] for f in P.CONTROL_FAMILIES]


def family_seed(pr, cipher, fam):
    if fam == P.C1M:  # amendment 3
        return P.load_amendment3()["new_control_family"]["seeds"][cipher]
    return pr["seeds"]["controls"] + FAMILY_ORDER.index((cipher, fam))


def chunks(idx, size):
    return [idx[i:i + size] for i in range(0, len(idx), size)]


def parse():
    p = argparse.ArgumentParser()
    p.add_argument("--seed", type=int, required=True)
    p.add_argument("--config", type=Path, required=True)
    p.add_argument("--cipher")
    p.add_argument("--family")
    p.add_argument("--variant")
    p.add_argument("--part", type=int, default=0)
    p.add_argument("--parts", type=int, default=1)
    p.add_argument("--chunk-dir", type=Path, default=RESULTS / "phase5" / "chunks")
    p.add_argument("--n-jobs", type=int)
    p.add_argument("--replicates", type=int, help="override the replicate count (reproducibility checks and tests only)")
    return p.parse_args()


def run_tasks(tasks, n_jobs):
    return Parallel(n_jobs=n_jobs)(delayed(P.run_replicates)({k: v for k, v in t.items() if not k.startswith("_")})
                                   for t in tasks)


def main() -> None:
    args = parse()
    cfg = load_config(args.config)
    pr = P.load_prereg()
    mode = cfg["mode"]
    n_jobs = args.n_jobs or pr["budget"]["n_jobs"]
    if mode == "chunk":
        cfg = {**cfg, "cipher": args.cipher, "family": args.family, "variant": args.variant,
               "part": args.part, "parts": args.parts, "n_jobs": n_jobs}
        if args.replicates:
            cfg["replicates_override"] = args.replicates
        out = args.chunk_dir / f"{args.cipher}_{args.family}_{args.variant}_p{args.part}of{args.parts}.json"
    elif mode == "merge":
        cfg = {**cfg, "cipher": args.cipher, "family": args.family}
        out = RESULTS / cfg.get("merged_dir", "phase5") / f"controls_{args.cipher}_{args.family}.json"
    else:
        out = None
    with Run(f"phase5_{mode}", args, cfg, out_path=out) as run:
        run.result["prereg_sha256"] = P.PREREG_SHA256
        run.result["amendments_applied"] = pr["amendments_applied"]
        if mode != "merge":
            run.result["model_sha256"] = P.verify_model(pr)
            ctx = P.control_context(pr)
        if mode == "gate":
            gate(run, cfg, pr, ctx, args, n_jobs)
        elif mode == "pilot":
            pilot(run, cfg, pr, ctx, args, n_jobs)
        elif mode == "chunk":
            chunk(run, cfg, pr, ctx, args, n_jobs)
        else:
            merge(run, cfg, pr, args)


def gate(run, cfg, pr, ctx, args, n_jobs):
    tasks = []
    for gi, g in enumerate(cfg["gate_configs"]):
        cipher, fam = g["cipher"], g["family"]
        vid = pr["targets"][cipher]["variants"][0]
        vseq = P.load_variants(pr, cipher)[vid]
        for ch in chunks(list(range(cfg["replicates"])), 10):
            tasks.append({"prereg": pr, "ctx": ctx, "family": "C3_english", "variant_seq": vseq, "variant_index": gi,
                          "configs": [fam], "gen_configs": [fam], "replicates": ch, "seed": args.seed, "cipher": cipher,
                          "_key": f"{vid}|{fam}"})
    outs = run_tasks(tasks, n_jobs)
    by = {}
    for t, o in zip(tasks, outs):
        fam = t["configs"][0]
        d = by.setdefault(t["_key"], {"ge": [], "exact": [], "cpu": 0.0, "settings": P.solver_settings(pr, t["cipher"])})
        for s, pt, m in zip(o["s"][fam], o["pt"][fam], o["meta"]):
            d["ge"].append(s >= m["truth_score_per_letter"] - 1e-9)
            d["exact"].append(pt == m["plaintext"])
        d["cpu"] += o["cpu_seconds"]
    res = {k: {"replicates": len(v["ge"]), "best_ge_truth_rate": float(np.mean(v["ge"])),
               "exact_recovery_rate": float(np.mean(v["exact"])), "passed": float(np.mean(v["ge"])) >= cfg["threshold"],
               "cpu_seconds": v["cpu"], "solver_settings": v["settings"]} for k, v in by.items()}
    run.result["gate_by_config"] = res
    run.result["threshold"] = cfg["threshold"]
    run.result["passed"] = all(v["passed"] for v in res.values())
    run.result["cpu_seconds"] = float(sum(o["cpu_seconds"] for o in outs))


def pilot(run, cfg, pr, ctx, args, n_jobs):
    tasks = []
    for cipher in ["Z13", "Z32"]:
        vs = P.load_variants(pr, cipher)
        for fam in P.CONTROL_FAMILIES:
            for vi, (vid, seq) in enumerate(vs.items()):
                reps = list(range(vi, cfg["replicates_per_cipher_family"], len(vs)))
                tasks.append({"prereg": pr, "ctx": ctx, "family": fam, "variant_seq": seq, "variant_index": vi,
                              "configs": pr["configurations"][cipher], "replicates": reps, "cipher": cipher,
                              "seed": args.seed + 100 * P.CONTROL_FAMILIES.index(fam) + (0 if cipher == "Z13" else 1000),
                              "_key": (cipher, fam, vid)})
    t0 = time.monotonic()
    outs = run_tasks(tasks, n_jobs)
    wall = time.monotonic() - t0
    per = {}
    for t, o in zip(tasks, outs):
        cipher, fam, vid = t["_key"]
        d = per.setdefault(f"{cipher}|{fam}", {"replicates": 0, "cpu_seconds": 0.0})
        d["replicates"] += len(o["index"])
        d["cpu_seconds"] += o["cpu_seconds"]
    proj = {}
    for k, d in per.items():
        cipher = k.split("|")[0]
        n = pr["replicates_per_family"][cipher] * len(pr["targets"][cipher]["variants"])
        proj[k] = {**d, "cpu_seconds_per_replicate": d["cpu_seconds"] / d["replicates"],
                   "projected_cpu_hours": d["cpu_seconds"] / d["replicates"] * n / 3600,
                   "budget_cpu_hours": pr["budget"]["experiments"][f"controls_{cipher}_per_family"]["cpu_hours"]}
        proj[k]["within_budget"] = proj[k]["projected_cpu_hours"] <= proj[k]["budget_cpu_hours"]
    run.result["projection"] = proj
    run.result["n_jobs"] = n_jobs
    run.result["wall_seconds_solving"] = wall
    src = P.heldout_sources(ctx["zip"])
    acc = {}
    rng = np.random.default_rng(args.seed + 7)
    for cipher in ["Z13", "Z32"]:
        for vid, seq in P.load_variants(pr, cipher).items():
            ids = P.to_ids(seq)
            N, S = len(ids), int(ids.max()) + 1
            for fam in pr["configurations"][cipher]:
                hits, draws = 0, 0
                t1 = time.process_time()
                while draws < cfg["acceptance_draws"]:
                    kind = ctx["c3_sources"][int(rng.integers(0, len(ctx["c3_sources"])))]
                    pt = P.draw_plaintext(src, N, rng, kind)
                    ct = P.encipher(pt, fam, rng, ctx["freq"], ctx["K_range"])
                    hits += len(np.unique(ct)) == S
                    draws += 1
                acc[f"{vid}|{fam}"] = {"draws": draws, "accepted": hits, "rate": hits / draws,
                                       "cpu_seconds_per_draw": (time.process_time() - t1) / draws,
                                       "below_stop_threshold_1e-5": hits / draws < 1e-5}
    run.result["c3_acceptance"] = acc
    run.result["stop"] = (not all(v["within_budget"] for v in proj.values())) or any(
        v["below_stop_threshold_1e-5"] for v in acc.values())


def chunk(run, cfg, pr, ctx, args, n_jobs):
    cipher, fam, vid = args.cipher, args.family, args.variant
    vids = pr["targets"][cipher]["variants"]
    vi = vids.index(vid)
    seq = P.load_variants(pr, cipher)[vid]
    n = cfg.get("replicates_override") or pr["replicates_per_family"][cipher]
    lo, hi = args.part * n // args.parts, (args.part + 1) * n // args.parts
    # seed_offset is 0 for the confirmatory run; Phase 8 replication sets it in its own config (configs/phase8/).
    seed = family_seed(pr, cipher, fam) + cfg.get("seed_offset", 0)
    if args.seed != seed:
        raise ValueError(f"--seed must be {seed} for {cipher}/{fam} (preregistered family seed + seed_offset)")
    tasks = [{"prereg": pr, "ctx": ctx, "family": fam, "variant_seq": seq, "variant_index": vi, "cipher": cipher,
              "configs": pr["configurations"][cipher], "replicates": ch, "seed": seed}
             for ch in chunks(list(range(lo, hi)), cfg["task_size"])]
    outs = run_tasks(tasks, n_jobs)
    d = {"index": [], "s": {c: [] for c in pr["configurations"][cipher]}, "cov": {c: [] for c in pr["configurations"][cipher]},
         "pt": {c: [] for c in pr["configurations"][cipher]}, "meta": []}
    for o in outs:
        d["index"] += o["index"]
        for c in d["s"]:
            d["s"][c] += o["s"][c]
            d["cov"][c] += o["cov"][c]
            d["pt"][c] += o["pt"][c]
        d["meta"] += o["meta"]
    run.result.update(cipher=cipher, family=fam, variant=vid, replicate_range=[lo, hi], n_total=n, seed=seed,
                      solver_settings=P.solver_settings(pr, cipher), data=d,
                      cpu_seconds=float(sum(o["cpu_seconds"] for o in outs)))


def merge(run, cfg, pr, args):
    cipher, fam = args.cipher, args.family
    n = args.replicates or pr["replicates_per_family"][cipher]
    if args.replicates:
        run.result["replicates_override"] = args.replicates  # test runs only; production merges never set it
    files = sorted(args.chunk_dir.glob(f"{cipher}_{fam}_*.json"))
    if not files:
        raise RuntimeError(f"no chunk files for {cipher}/{fam} in {args.chunk_dir}")
    seen = {}
    commits, problems, cpu = set(), [], 0.0
    res = {}
    for fpath in files:
        raw = fpath.read_bytes()
        d = json.loads(raw)
        m, r = d["meta"], d["result"]
        if m["status"] != "complete":
            problems.append(f"{fpath.name}: status {m['status']}")
        if m["git"]["dirty"]:
            problems.append(f"{fpath.name}: dirty working tree")
        if r["prereg_sha256"] != P.PREREG_SHA256 or r["amendments_applied"] != pr["amendments_applied"]:
            problems.append(f"{fpath.name}: preregistration or amendments differ")
        if r["seed"] != family_seed(pr, cipher, fam) + cfg.get("seed_offset", 0) or r["n_total"] != n:
            problems.append(f"{fpath.name}: seed or replicate count differs")
        commits.add(m["git"]["commit"])
        cpu += r["cpu_seconds"]
        vid = r["variant"]
        v = res.setdefault(vid, {"index": [], "s": {c: [] for c in r["data"]["s"]}, "cov": {c: [] for c in r["data"]["s"]},
                                 "pt": {c: [] for c in r["data"]["s"]}, "meta": []})
        for i in r["data"]["index"]:
            if i in seen.setdefault(vid, set()):
                problems.append(f"{fpath.name}: replicate {vid}#{i} duplicated")
            seen[vid].add(i)
        v["index"] += r["data"]["index"]
        for c in v["s"]:
            v["s"][c] += r["data"]["s"][c]
            v["cov"][c] += r["data"]["cov"][c]
            v["pt"][c] += r["data"]["pt"][c]
        v["meta"] += r["data"]["meta"]
        run.result.setdefault("chunks", []).append({"file": fpath.name, "sha256": hashlib.sha256(raw).hexdigest(),
                                                   "commit": m["git"]["commit"], "variant": vid,
                                                   "range": r["replicate_range"], "cpu_seconds": r["cpu_seconds"],
                                                   "wall_seconds": m["wall_clock_seconds"]})
    for vid in pr["targets"][cipher]["variants"]:
        missing = set(range(n)) - seen.get(vid, set())
        if missing:
            problems.append(f"{vid}: {len(missing)} replicates missing (first {sorted(missing)[:5]})")
    if len(commits) != 1:
        problems.append(f"chunks come from {len(commits)} commits: {sorted(commits)}")
    elif run.meta["git"]["commit"] not in commits:
        problems.append(f"chunks come from commit {sorted(commits)[0]}, merge runs at {run.meta['git']['commit']}")
    run.result["problems"] = problems
    run.result["complete"] = not problems
    if problems:
        raise RuntimeError("merge refused: " + "; ".join(problems[:10]))
    run.result["chunk_commit"] = commits.pop()
    out = {}
    for vid, d in res.items():
        order = np.argsort(d["index"])
        s = {c: np.round(np.array(v)[order], 6) for c, v in d["s"].items()}
        cov = {c: np.round(np.array(v)[order], 4) for c, v in d["cov"].items()}
        T = P.tmax(s, s)
        top = np.argsort(-T)[:cfg["sample_top"]]
        meta = [d["meta"][i] for i in order]
        pts = {c: [d["pt"][c][i] for i in order] for c in d["pt"]}
        out[vid] = {
            "replicates": len(order), "s": s, "cov": cov,
            "own_T_top_samples": [{"replicate": int(i), "T_own": float(T[i]),
                                   "outputs": {c: {"plaintext": pts[c][i], "s": float(s[c][i]), "cov": float(cov[c][i])} for c in s},
                                   **(meta[i] or {})} for i in top],
        }
        if fam == "C3_english":
            out[vid]["c3"] = {
                "sources": {k: sum(m["source"] == k for m in meta) for k in pr["controls"]["C3_english"]["plaintext_sources"]},
                "encipher_family": {k: sum(m["encipher_family"] == k for m in meta) for k in pr["configurations"][cipher]},
                "total_tries": int(sum(m["tries"] for m in meta)),
                "truth_score_per_letter": np.round([m["truth_score_per_letter"] for m in meta], 6),
                "encipher_family_by_replicate": [m["encipher_family"] for m in meta],
            }
        if fam == "C4_zodiac_windows":
            out[vid]["c4_sources"] = {k: sum(m["source"].startswith(k) for m in meta) for k in ["Z408", "Z340"]}
    run.result["variants"] = out
    b = pr["budget"]["experiments"][f"controls_{cipher}_per_family"]["cpu_hours"]
    run.result["cpu_seconds"] = cpu
    run.result["budget"] = {"cpu_hours": cpu / 3600, "cpu_hours_budget": b, "within": cpu <= 3600 * b}


if __name__ == "__main__":
    main()
