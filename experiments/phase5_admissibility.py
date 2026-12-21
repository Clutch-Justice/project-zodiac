"""Phase 5 admissibility (PREREGISTRATION.md section 8; descriptive, never used in the decision).

For each target configuration: re-solve with the admissibility restarts; count distinct restart outputs
within margin_log10 of the best, and how many of those look meaningful (word coverage >= threshold).
The same for C3 control replicates per variant and configuration. Target strings go only to
private/phase5/admissibility_targets.json; results/ holds counts and coverage values.
"""
from __future__ import annotations

import json
import sys
from pathlib import Path

import numpy as np
from joblib import Parallel, delayed

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))
from zodiac import ledger  # noqa: E402
from zodiac import phase5 as P  # noqa: E402
from zodiac.runmeta import ROOT, Run, config_hash, git_commit, load_config, now_iso, parse_args  # noqa: E402


def admit(ids, fam, lm, rng, pr, words, cov_thr, cipher):
    ad, sv = pr["admissibility"], P.solver_settings(pr, cipher)
    res = P.solve(ids, fam, lm, rng, ad["restarts"], ad["sweeps"], sv["tau_start_per_letter"], sv["tau_end_per_letter"],
                  implementation=sv.get("implementation", "sequential"))
    best = max(r.score for r in res)
    near = {}
    for r in res:
        if r.score >= best - ad["margin_log10"]:
            near[r.plaintext] = max(near.get(r.plaintext, -np.inf), r.score)
    covs = {p: P.word_coverage(p, words) for p in near}
    return {"best_s": best / len(ids), "distinct_near_best": len(near),
            "meaningful_near_best": int(sum(c >= cov_thr for c in covs.values())),
            "max_cov_near_best": max(covs.values())}, near


def task(t):
    import time

    t0 = time.process_time()
    pr = t["prereg"]
    ctx = dict(t["ctx"])
    ctx["src"] = P.heldout_sources(ctx["zip"])
    lm = P.get_lm(str(ROOT / pr["scoring"]["model_file"]))
    words = P.training_words(ctx["zip"])
    out = []
    for r in t["replicates"]:
        rng = np.random.default_rng([t["seed"], t["vi"], t["fi"], r])
        rep = P.make_control("C3_english", t["seq"], t["gen_configs"], rng, ctx)
        m, _ = admit(P.to_ids(rep["ids"]), t["fam"], lm, rng, pr, words, t["cov_thr"], t["cipher"])
        out.append(m)
    return out, time.process_time() - t0


def main() -> None:
    """side = controls (C3 replicates; may run on public CI) | targets (Z13/Z32; local only, strings to private/).
    The report combines results/phase5/admissibility_controls.json and results/phase5/admissibility_targets.json."""
    args = parse_args()
    cfg = load_config(args.config)
    pr = P.load_prereg()
    side = cfg["side"]
    with Run(f"phase5_admissibility_{side}", args, cfg) as run:
        run.result["amendments_applied"] = pr["amendments_applied"]
        P.verify_model(pr)
        ctx = P.control_context(pr)
        thr = cfg["meaningful_cov_threshold"]
        if side == "targets":
            P.refuse_on_ci("phase5_admissibility targets side")
            lm = P.get_lm(str(ROOT / pr["scoring"]["model_file"]))
            words = P.training_words(ctx["zip"])
            tgt_pub, tgt_priv = {}, {}
            for ci, cipher in enumerate(["Z13", "Z32"]):
                for vi, (vid, seq) in enumerate(P.load_variants(pr, cipher).items()):
                    for fi, fam in enumerate(pr["configurations"][cipher]):
                        rng = np.random.default_rng([args.seed, 99, ci, vi, fi])
                        m, near = admit(P.to_ids(seq), fam, lm, rng, pr, words, thr, cipher)
                        tgt_pub[f"{vid}|{fam}"] = m
                        tgt_priv[f"{vid}|{fam}"] = sorted(near.items(), key=lambda kv: -kv[1])
            out = ROOT / "private" / "phase5" / "admissibility_targets.json"
            out.parent.mkdir(parents=True, exist_ok=True)
            out.write_text(json.dumps(tgt_priv, indent=1) + "\n")
            run.result["targets"] = tgt_pub
            run.result["private_file"] = "private/phase5/admissibility_targets.json (git-ignored; target strings)"
            # R-07 correction (2026-12-21): every solve against a target gets a ledger row. Same configuration as the
            # primary solve (P.ledger_params), so these rows count 0 toward the denominator.
            git = git_commit()
            rows = [{"trial_id": f"P5-ADM-{k.replace('|', '-')}", "timestamp": now_iso(), "phase": "5",
                     "cipher": k.split(".")[0], "method": f"admissibility_{k.split('|')[1]}",
                     "parameters_hash": config_hash(P.ledger_params(pr, k.split(".")[0], k.split("|")[0], k.split("|")[1]))[:16],
                     "transcription_variant": k.split("|")[0], "corpus": f"brown_order5:{pr['scoring']['model_sha256'][:12]}",
                     "seed": args.seed, "git_commit": git["commit"], "result_file": cfg["output"], "status": "complete"}
                    for k in tgt_pub]
            ledger.append(rows)
            run.result["ledger_rows_appended"] = [r["trial_id"] for r in rows]
            return
        tasks, keys = [], []
        n = pr["admissibility"]["control_replicates"]
        for ci, cipher in enumerate(["Z13", "Z32"]):
            for vi, (vid, seq) in enumerate(P.load_variants(pr, cipher).items()):
                for fi, fam in enumerate(pr["configurations"][cipher]):
                    for part in range(5):
                        tasks.append({"prereg": pr, "ctx": ctx, "seq": seq, "fam": fam, "gen_configs": pr["configurations"][cipher],
                                      "vi": vi + 10 * ci, "fi": fi, "cipher": cipher, "seed": args.seed, "cov_thr": thr,
                                      "replicates": list(range(part, n, 5))})
                        keys.append(f"{vid}|{fam}")
        outs = Parallel(n_jobs=pr["budget"]["n_jobs"])(delayed(task)(t) for t in tasks)
        ctl = {}
        for k, (o, _) in zip(keys, outs):
            ctl.setdefault(k, []).extend(o)
        run.result["controls_C3"] = {k: {"replicates": len(lst),
                                         "distinct_near_best": [x["distinct_near_best"] for x in lst],
                                         "meaningful_near_best": [x["meaningful_near_best"] for x in lst],
                                         "max_cov_near_best": [round(x["max_cov_near_best"], 4) for x in lst]}
                                     for k, lst in ctl.items()}
        cpu = sum(c for _, c in outs)
        b = pr["budget"]["experiments"]["admissibility"]["cpu_hours"]
        run.result["budget"] = {"control_cpu_hours": cpu / 3600, "cpu_hours_budget": b, "within": cpu <= 3600 * b}


if __name__ == "__main__":
    main()
