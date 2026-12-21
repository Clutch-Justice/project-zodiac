"""Phase 8: build the claims ledger handed to the adversarial reviewer (results/phase8/claims_under_review.json).
Every value is read from a result file by the paths in configs/phase8/claims.yaml; nothing is typed by hand."""
from __future__ import annotations

import csv
import glob
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))
from zodiac.runmeta import Run, load_config, parse_args  # noqa: E402


def resolve(obj, path):
    if not path:
        return [obj]
    k, rest = path[0], path[1:]
    if k == "*":
        return [v for key in obj for v in resolve(obj[key], rest)] if isinstance(obj, dict) else []
    return resolve(obj[k], rest) if isinstance(obj, dict) and k in obj else []


def ledger_counts(path):
    rows = list(csv.DictReader(open(path)))
    by_phase = {}
    for r in rows:
        by_phase[r["phase"]] = by_phase.get(r["phase"], 0) + 1
    return {"rows": len(rows), "rows_counting_toward_denominator": sum(r["counts_toward_denominator"] in ("1", "true", "True", "yes") for r in rows),
            "rows_by_phase": by_phase}


def main() -> None:
    args = parse_args()
    cfg = load_config(args.config)
    with Run("phase8_claims", args, cfg) as run:
        out = []
        for c in cfg["claims"]:
            if c["path"] == ["ledger_counts"]:
                val, files = ledger_counts(ROOT / c["file"]), [c["file"]]
            else:
                files = sorted(str(Path(f).relative_to(ROOT)) for f in glob.glob(str(ROOT / c["file"])))
                vals = [v for f in files for v in resolve(json.loads((ROOT / f).read_text())["result"], c["path"])]
                if not vals:
                    raise KeyError(f"{c['id']}: no value at {c['path']} in {c['file']}")
                red = c.get("reduce")
                val = (min(vals) if red == "min" else max(vals) if red == "max" else all(vals) if red == "all"
                       else any(vals) if red == "any" else vals if red == "list" else vals[0])
                if red == "list" and all(isinstance(v, str) for v in vals):
                    val = {v: vals.count(v) for v in sorted(set(vals))}
            out.append({"id": c["id"], "phase": c["phase"], "statement": c["statement"], "value": val,
                        "source_files": files, "path": c["path"], "reduce": c.get("reduce")})
        (ROOT / cfg["claims_out"]).parent.mkdir(parents=True, exist_ok=True)
        (ROOT / cfg["claims_out"]).write_text(json.dumps({"generated_by": "experiments/phase8_claims.py",
                                                         "claims": out}, indent=1) + "\n")
        run.result["n_claims"] = len(out)


if __name__ == "__main__":
    main()
