"""Phase 5 controls (PREREGISTRATION.md section 9). Modes: gate | pilot | controls.

gate:     solver gate (section 11 step 1): injective solver on monoalphabetic C3 controls of Z13.canonical's (N, S).
pilot:    pilot timing (step 2): replicates of every control family, CPU projection, C3 acceptance rates.
controls: one (cipher, control family): every variant x replicate x configuration (steps 3-4).
No Z13/Z32 sequence is solved here; C2 permutes a variant's glyph sequence (its frequency profile).
"""
from __future__ import annotations

import sys
import time
from pathlib import Path

import numpy as np
from joblib import Parallel, delayed

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))
from zodiac import phase5 as P  # noqa: E402
from zodiac.runmeta import Run, load_config, parse_args  # noqa: E402


def chunks(idx, size):
    return [idx[i:i + size] for i in range(0, len(idx), size)]


def main() -> None:
    args = parse_args()
    cfg = load_config(args.config)
    pr = P.load_prereg()
    with Run(f"phase5_{cfg['mode']}", args, cfg) as run:
        run.result["prereg_sha256"] = P.PREREG_SHA256
        run.result["model_sha256"] = P.verify_model(pr)
        ctx = P.control_context(pr)
        n_jobs = pr["budget"]["n_jobs"]
        tasks = []
        if cfg["mode"] == "gate":
            vseq = P.load_variants(pr, "Z13")["Z13.canonical"]
            for ch in chunks(list(range(cfg["replicates"])), 20):
                tasks.append({"prereg": pr, "ctx": ctx, "family": "C3_english", "variant_seq": vseq, "variant_index": 0,
                              "configs": ["monoalphabetic"], "gen_configs": ["monoalphabetic"], "replicates": ch,
                              "seed": args.seed})
        elif cfg["mode"] == "pilot":
            for cipher in ["Z13", "Z32"]:
                vs = P.load_variants(pr, cipher)
                for fi, fam in enumerate(P.CONTROL_FAMILIES):
                    for vi, (vid, seq) in enumerate(vs.items()):
                        reps = list(range(vi, cfg["replicates_per_cipher_family"], len(vs)))
                        tasks.append({"prereg": pr, "ctx": ctx, "family": fam, "variant_seq": seq, "variant_index": vi,
                                      "configs": pr["configurations"][cipher], "replicates": reps,
                                      "seed": args.seed + 100 * fi + (0 if cipher == "Z13" else 1000),
                                      "_key": (cipher, fam, vid)})
        else:
            cipher, fam = cfg["cipher"], cfg["family"]
            vs = P.load_variants(pr, cipher)
            n = pr["replicates_per_family"][cipher]
            for vi, (vid, seq) in enumerate(vs.items()):
                for ch in chunks(list(range(n)), cfg["chunk"]):
                    tasks.append({"prereg": pr, "ctx": ctx, "family": fam, "variant_seq": seq, "variant_index": vi,
                                  "configs": pr["configurations"][cipher], "replicates": ch, "seed": args.seed,
                                  "_key": (cipher, fam, vid)})
        outs = Parallel(n_jobs=n_jobs)(delayed(P.run_replicates)({k: v for k, v in t.items() if k != "_key"}) for t in tasks)
        cpu = float(sum(o["cpu_seconds"] for o in outs))
        run.result["cpu_seconds"] = cpu

        if cfg["mode"] == "gate":
            meta = [m for o in outs for m in o["meta"]]
            s = np.array([x for o in outs for x in o["s"]["monoalphabetic"]])
            truth = np.array([m["truth_score_per_letter"] for m in meta])
            ge = s >= truth - 1e-9
            exact = [p == m["plaintext"] for o in outs for p, m in zip(o["pt"]["monoalphabetic"], o["meta"])]
            rate = float(ge.mean())
            run.result["gate"] = {"replicates": len(s), "best_ge_truth_rate": rate, "exact_recovery_rate": float(np.mean(exact)),
                                  "threshold": cfg["threshold"], "passed": rate >= cfg["threshold"],
                                  "sources": {k: sum(m["source"] == k for m in meta) for k in ctx["c3_sources"]}}
            run.result["budget"] = {"cpu_hours_budget": pr["budget"]["experiments"]["solver_gate"]["cpu_hours"],
                                    "within": cpu <= 3600 * pr["budget"]["experiments"]["solver_gate"]["cpu_hours"]}
            return

        if cfg["mode"] == "pilot":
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
            # C3 acceptance per variant and enciphering family, with the full preregistered source mix
            src = P.heldout_sources(ctx["zip"])
            acc = {}
            rng = np.random.default_rng(args.seed + 7)
            for cipher in ["Z13", "Z32"]:
                for vid, seq in P.load_variants(pr, cipher).items():
                    ids = P.to_ids(seq)
                    N, S = len(ids), int(ids.max()) + 1
                    for fam in pr["configurations"][cipher]:
                        hits, draws = 0, 0
                        t0 = time.process_time()
                        while draws < cfg["acceptance_draws"]:
                            kind = ctx["c3_sources"][int(rng.integers(0, len(ctx["c3_sources"])))]
                            pt = P.draw_plaintext(src, N, rng, kind)
                            ct = P.encipher(pt, fam, rng, ctx["freq"], ctx["K_range"])
                            hits += len(np.unique(ct)) == S
                            draws += 1
                        acc[f"{vid}|{fam}"] = {"draws": draws, "accepted": hits, "rate": hits / draws,
                                               "cpu_seconds_per_draw": (time.process_time() - t0) / draws,
                                               "below_stop_threshold_1e-5": hits / draws < 1e-5}
            run.result["c3_acceptance"] = acc
            run.result["stop"] = (not all(v["within_budget"] for v in proj.values())) or any(
                v["below_stop_threshold_1e-5"] for v in acc.values())
            return

        # controls
        res = {}
        for t, o in zip(tasks, outs):
            vid = t["_key"][2]
            d = res.setdefault(vid, {"index": [], "s": {c: [] for c in o["s"]}, "cov": {c: [] for c in o["s"]},
                                     "pt": {c: [] for c in o["s"]}, "meta": []})
            d["index"] += o["index"]
            for c in o["s"]:
                d["s"][c] += o["s"][c]
                d["cov"][c] += o["cov"][c]
                d["pt"][c] += o["pt"][c]
            d["meta"] += o["meta"]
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
                                       **({k: v for k, v in meta[i].items()} if meta[i] else {})} for i in top],
            }
            if fam == "C3_english":
                out[vid]["c3"] = {
                    "sources": {k: sum(m["source"] == k for m in meta) for k in ctx["c3_sources"]},
                    "encipher_family": {k: sum(m["encipher_family"] == k for m in meta) for k in pr["configurations"][cipher]},
                    "total_tries": int(sum(m["tries"] for m in meta)),
                    "truth_score_per_letter": np.round([m["truth_score_per_letter"] for m in meta], 6),
                    "encipher_family_by_replicate": [m["encipher_family"] for m in meta],
                }
            if fam == "C4_zodiac_windows":
                out[vid]["c4_sources"] = {k: sum(m["source"].startswith(k) for m in meta) for k in ["Z408", "Z340"]}
        run.result["variants"] = out
        b = pr["budget"]["experiments"][f"controls_{cipher}_per_family"]["cpu_hours"]
        run.result["budget"] = {"cpu_hours": cpu / 3600, "cpu_hours_budget": b, "within": cpu <= 3600 * b}


if __name__ == "__main__":
    main()
