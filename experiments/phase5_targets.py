"""Phase 5 targets (PREREGISTRATION.md section 11 step 5): every frozen Z13/Z32 variant x preregistered
configuration, solved once with the same settings as the controls.

SAFETY / OUTPUT RULE (section 12): solver output strings for Z13 and Z32 are written ONLY to
private/phase5/ (git-ignored). results/ receives scores, word coverage and sha256 hashes. This script
never prints a target string. One ledger row per (cipher, variant, configuration).
"""
from __future__ import annotations

import hashlib
import json
import sys
from pathlib import Path

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))
from zodiac import ledger  # noqa: E402
from zodiac import phase5 as P  # noqa: E402
from zodiac.runmeta import ROOT, Run, config_hash, git_commit, load_config, now_iso, parse_args  # noqa: E402


def main() -> None:
    P.refuse_on_ci("phase5_targets")
    args = parse_args()
    cfg = load_config(args.config)
    pr = P.load_prereg()
    for name in cfg["required_control_results"]:
        d = json.loads((ROOT / name).read_text())
        if d["meta"]["status"] == "error":
            raise RuntimeError(f"control result {name} has status error; targets must not run")
    with Run("phase5_targets", args, cfg) as run:
        run.result["prereg_sha256"] = P.PREREG_SHA256
        run.result["amendments_applied"] = pr["amendments_applied"]
        run.result["model_sha256"] = P.verify_model(pr)
        lm = P.get_lm(str(ROOT / pr["scoring"]["model_file"]))
        words = P.training_words(str(ROOT / "corpora" / "brown_raw" / "brown.zip"))
        private = {}
        public = {}
        rows = []
        git = git_commit()
        for ci, cipher in enumerate(["Z13", "Z32"]):
            sv = P.solver_settings(pr, cipher)
            for vi, (vid, seq) in enumerate(P.load_variants(pr, cipher).items()):
                ids = P.to_ids(seq)
                N = len(ids)
                for fi, fam in enumerate(pr["configurations"][cipher]):
                    rng = np.random.default_rng([args.seed, ci, vi, fi])
                    res = P.solve(ids, fam, lm, rng, sv["restarts"], sv["sweeps"], sv["tau_start_per_letter"],
                                  sv["tau_end_per_letter"], implementation=sv.get("implementation", "sequential"))
                    b = max(res, key=lambda x: x.score)
                    key = f"{vid}|{fam}"
                    private[key] = {"best_plaintext": b.plaintext, "restart_plaintexts": [r.plaintext for r in res],
                                    "restart_scores": [r.score for r in res]}
                    public[key] = {"cipher": cipher, "variant": vid, "family": fam, "N": N,
                                   "s": round(b.score / N, 6), "cov": round(P.word_coverage(b.plaintext, words), 4),
                                   "best_plaintext_sha256": hashlib.sha256(b.plaintext.encode()).hexdigest()}
                    params = {"family": fam, "solver": sv, "prereg_sha256": P.PREREG_SHA256,
                              "amendments": [a["sha256"] for a in pr["amendments_applied"]]}
                    rows.append({"trial_id": f"P5-{vid}-{fam}", "timestamp": now_iso(), "phase": "5", "cipher": cipher,
                                 "method": f"prereg_primary_{fam}", "parameters_hash": config_hash(params)[:16],
                                 "transcription_variant": vid,
                                 "corpus": f"brown_order5:{run.result['model_sha256'][:12]}", "seed": args.seed,
                                 "git_commit": git["commit"], "result_file": cfg["output"], "status": "complete"})
        out = ROOT / "private" / "phase5" / "targets.json"
        out.parent.mkdir(parents=True, exist_ok=True)
        out.write_text(json.dumps(private, indent=1) + "\n")
        run.result["targets"] = public
        run.result["private_file"] = "private/phase5/targets.json (git-ignored; target strings)"
        ledger.append(rows)
        run.result["ledger_rows_appended"] = [r["trial_id"] for r in rows]


if __name__ == "__main__":
    main()
