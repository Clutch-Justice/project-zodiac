"""Compare Phase 0 result files from the current environment with those committed at a baseline ref
(the CPython 3.9.6 / numpy 2.0.2 run). Run metadata (times, commit, durations) is excluded."""
from __future__ import annotations

import json
import subprocess
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))
from zodiac.runmeta import ROOT, Run, load_config, parse_args  # noqa: E402

sys.path.insert(0, str(Path(__file__).resolve().parent))
from phase0_prior_rerun import deep_diff  # noqa: E402


def at_ref(ref: str, rel: str):
    out = subprocess.run(["git", "show", f"{ref}:{rel}"], cwd=ROOT, capture_output=True, text=True, check=True).stdout
    return json.loads(out)


def main() -> None:
    args = parse_args()
    cfg = load_config(args.config)
    with Run("phase0_env_migration_diff", args, cfg) as run:
        R = run.result
        R["baseline_ref"] = cfg["baseline_ref"]
        R["baseline_environment"] = at_ref(cfg["baseline_ref"], "results/environment.json")["result"]["environment"]
        R["current_environment"] = json.loads((ROOT / "results/environment.json").read_text())["result"]["environment"]
        files = {}
        for rel in cfg["files"]:
            old = at_ref(cfg["baseline_ref"], rel)["result"]
            new = json.loads((ROOT / rel).read_text())["result"]
            diffs = deep_diff(old, new, tol=cfg["float_tolerance"])
            ignored = [d for d in diffs if any(d["path"].startswith(p) for p in cfg["expected_changes"])]
            other = [d for d in diffs if d not in ignored]
            files[rel] = {"n_differences": len(other), "differences": other,
                          "n_expected_bookkeeping_changes": len(ignored), "expected_bookkeeping_changes": ignored}
        R["files"] = files
        R["n_unexpected_differences"] = sum(f["n_differences"] for f in files.values())


if __name__ == "__main__":
    main()
