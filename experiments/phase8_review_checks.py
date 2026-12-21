"""Phase 8: recompute the numbers behind the adversarial reviewer's findings R-01..R-12 from code and results."""
from __future__ import annotations

import json
import re
import sys
from collections import Counter
from pathlib import Path

import numpy as np

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))
from zodiac import ledger  # noqa: E402
from zodiac import phase5 as P  # noqa: E402
from zodiac.runmeta import Run, load_config, parse_args  # noqa: E402

J = lambda p: json.loads((ROOT / p).read_text())["result"]  # noqa: E731


def pairs(ids):
    c = Counter(np.asarray(ids).tolist())
    return int(sum(v * (v - 1) // 2 for v in c.values()))


def main() -> None:
    args = parse_args()
    cfg = load_config(args.config)
    pr = P.load_prereg()
    alpha = cfg["alpha"]
    with Run("phase8_review_checks", args, cfg) as run:
        R = run.result
        an = J("results/phase5/analysis.json")["ciphers"]
        rows = ledger.read_rows()
        ctl = {c: {f: J(f"results/phase5/controls_{c}_{f}.json")["variants"] for f in P.CONTROL_FAMILIES} for c in ["Z13", "Z32"]}
        tg = J("results/phase5/targets.json")["targets"]

        # R-01 / R-03: denominator now versus at analysis time; smallest achievable and observed corrected p
        r01 = {}
        for c in ["Z13", "Z32"]:
            counted = [r for r in rows if r["cipher"] == c and r["counts_toward_denominator"] == "1"]
            B_now = 1 + sum(not r["method"].startswith("prereg_primary_") for r in counted)
            n = pr["replicates_per_family"][c]
            raw = [fam["p"] for v in an[c]["variants"].values() for fam in v["families"].values()]
            r01[c] = {"B_at_analysis": an[c]["B"], "B_now": B_now, "replicates_per_family": n,
                      "min_achievable_corrected_p_at_analysis": an[c]["B"] / (n + 1),
                      "min_achievable_corrected_p_now": B_now / (n + 1), "alpha": alpha,
                      "rule_attainable_now": B_now / (n + 1) < alpha,
                      "smallest_raw_p": min(raw), "smallest_corrected_p_at_analysis": min(1, an[c]["B"] * min(raw)),
                      "smallest_corrected_p_now": min(1, B_now * min(raw))}
        R["R01_R03_denominator"] = r01

        # R-01 / R-02: power of the primary rule (excluding C3) and of the C1+C2 compatibility test on genuine
        # enciphered English (C3 replicates used as targets), at the analysis-time B.
        pw = {}
        for c in ["Z13", "Z32"]:
            B = an[c]["B"]
            for vid in pr["targets"][c]["variants"]:
                x = {k: np.asarray(v, float) for k, v in ctl[c]["C3_english"][vid]["s"].items()}
                pv, raw = {}, {}
                for g in ["C1_uniform", "C2_profile", "C4_zodiac_windows"]:
                    refg = {k: np.asarray(v, float) for k, v in ctl[c][g][vid]["s"].items()}
                    raw[g] = P.loo_p(P.tmax(refg, refg), P.tmax(x, refg), exclude_self=False)
                    pv[g] = np.minimum(1.0, B * raw[g])
                pw[vid] = {"c3_replicates": int(len(pv["C1_uniform"])),
                           "share_pass_vs_each": {g: float(np.mean(p < alpha)) for g, p in pv.items()},
                           "share_pass_C1_and_C2": float(np.mean((pv["C1_uniform"] < alpha) & (pv["C2_profile"] < alpha))),
                           "share_pass_C1_C2_C4": float(np.mean((pv["C1_uniform"] < alpha) & (pv["C2_profile"] < alpha) & (pv["C4_zodiac_windows"] < alpha))),
                           "median_raw_p_vs_C2": float(np.median(raw["C2_profile"])),
                           "median_raw_p_vs_C1": float(np.median(raw["C1_uniform"]))}
        R["R01_R02_power_on_enciphered_english"] = pw

        # R-04: C1 matching (distinct symbols S and repeated pairs) versus the target
        rng = np.random.default_rng(args.seed)
        r04 = {}
        for c in ["Z13", "Z32"]:
            for vid, seq in P.load_variants(pr, c).items():
                ids = P.to_ids(seq)
                N, S = len(ids), int(ids.max()) + 1
                sims = [P.make_control("C1_uniform", seq, [], rng, {})["ids"] for _ in range(cfg["c1_regenerate_per_variant"])]
                r04[vid] = {"target_S": S, "target_repeated_pairs": pairs(ids),
                            "C1_mean_S": float(np.mean([len(set(s.tolist())) for s in sims])),
                            "C1_mean_repeated_pairs": float(np.mean([pairs(s) for s in sims])),
                            "C1_share_S_equal_target": float(np.mean([len(set(s.tolist())) == S for s in sims]))}
        R["R04_C1_matching"] = r04

        # R-05: seed dependence of the target statistic: primary run versus the admissibility re-solve (same settings)
        ad = J("results/phase5/admissibility_targets.json")["targets"]
        diffs = {k: ad[k]["best_s"] - tg[k]["s"] for k in tg}
        R["R05_target_seed_dependence"] = {"configurations": len(diffs),
                                           "admissibility_higher": sum(d > 1e-6 for d in diffs.values()),
                                           "max_increase": max(diffs.values()), "largest": sorted(diffs.items(), key=lambda kv: -kv[1])[:5]}

        # R-06: Phase 5 primary rows that share a parameters_hash across transcription variants
        prim = [r for r in rows if r["method"].startswith("prereg_primary_")]
        R["R06_ledger_variant_hash"] = {
            "primary_rows": len(prim),
            "primary_rows_counted": sum(r["counts_toward_denominator"] == "1" for r in prim),
            "distinct_cipher_variant_method": len({(r["cipher"], r["transcription_variant"], r["method"]) for r in prim}),
            "distinct_cipher_parameters_hash": len({(r["cipher"], r["parameters_hash"]) for r in prim})}

        # R-07: target-side admissibility writes no ledger rows
        src = (ROOT / "experiments" / "phase5_admissibility.py").read_text()
        R["R07_admissibility_ledger"] = {"ledger_append_in_script": "ledger.append" in src,
                                         "target_configurations_solved": len(ad),
                                         "ledger_rows_with_admissibility_result_file": sum("admissibility" in r["result_file"] for r in rows)}

        # R-08 / R-09: blind-window convergence and completeness
        bw = J("results/phase2/blind_windows.json")
        r08 = {}
        for cond, byL in bw["conditions"].items():
            for L, v in byL.items():
                if L == "full_text":
                    continue
                a = v["all_windows"]
                r08[f"{cond}|{L}"] = {"n": a["n"], "mean_distinct_restart_outputs": a["mean_distinct_restart_outputs"],
                                      "restarts": bw["solver_settings"]["short"]["restarts"], "confident": a["confident"]}
        R["R08_R09_blind"] = {"windows": r08, "status": json.loads((ROOT / "results/phase2/blind_windows.json").read_text())["meta"]["status"]}

        # R-10: Phase 3 verdict counts, original rule versus the rule added after the first run
        lim = J("results/phase3/limits.json")["variants"]
        orig = Counter(f.get("verdict") for v in lim.values() for f in v["families"].values())
        ctx = Counter(f.get("verdict_context_aware") for v in lim.values() for f in v["families"].values())
        R["R10_phase3_verdicts"] = {"original_rule": dict(orig), "context_aware_rule": dict(ctx),
                                    "rows": sum(orig.values())}

        # R-12: Phase 6 E1 tests with identical decipherment scores
        e1 = J("results/phase6/key_reuse.json")["E1_key_reuse"]["results"]
        bykey = Counter((k.split("|")[1], round(v["s"], 9), v["N"]) for k, v in e1.items())
        R["R12_E1_duplicates"] = {"tests": len(e1), "distinct_by_key_score_length": len(bykey),
                                  "min_p_score": min(v["p_score"] for v in e1.values())}


if __name__ == "__main__":
    main()
