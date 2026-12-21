"""Phase 8 fixes: append ledger correction rows for findings R-06 and R-07 (configs/phase8/fixes/ledger_corrections.yaml).
Original rows are never edited. Refuses to run twice."""
from __future__ import annotations

import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))
from zodiac import ledger  # noqa: E402
from zodiac import phase5 as P  # noqa: E402
from zodiac.runmeta import Run, config_hash, load_config, now_iso, parse_args  # noqa: E402


def main() -> None:
    args = parse_args()
    cfg = load_config(args.config)
    pr = P.load_prereg()
    with Run("phase8_ledger_corrections", args, cfg) as run:
        rows = ledger.read_rows()
        if any(r["trial_id"].endswith("-KEYFIX") for r in rows):
            raise RuntimeError("corrections already applied")
        before = {"rows": len(rows), "counted": ledger.denominator(rows) if hasattr(ledger, "denominator") else
                  sum(r["counts_toward_denominator"] == "1" for r in rows)}
        prim = [r for r in rows if r["phase"] == "5" and r["method"].startswith("prereg_primary_")]
        check, fix = [], []
        for r in prim:
            cipher, vid, fam = r["cipher"], r["transcription_variant"], r["method"].removeprefix("prereg_primary_")
            h = config_hash(P.ledger_params(pr, cipher, vid, fam))[:16]
            if vid == pr["targets"][cipher]["variants"][0]:
                check.append(h == r["parameters_hash"])
                continue
            fix.append({**{k: r[k] for k in ledger.FIELDS if k != "counts_toward_denominator"},
                        "trial_id": r["trial_id"] + "-KEYFIX", "timestamp": now_iso(), "phase": "8-correction",
                        "parameters_hash": h})
        if not all(check):
            raise RuntimeError("canonical-variant keys do not reproduce the logged hashes")
        ledger.append(fix)
        adm = []
        for spec in cfg["admissibility_runs"]:
            d = json.loads((ROOT / spec["result"]).read_text())
            for k in d["result"]["targets"]:
                vid, fam = k.split("|")
                cipher = vid.split(".")[0]
                adm.append({"trial_id": f"P5-ADM-{vid}-{fam}{spec['suffix']}", "timestamp": d["meta"]["start_utc"],
                            "phase": spec["phase"], "cipher": cipher, "method": f"admissibility_{fam}",
                            "parameters_hash": config_hash(P.ledger_params(pr, cipher, vid, fam))[:16],
                            "transcription_variant": vid,
                            "corpus": f"brown_order5:{pr['scoring']['model_sha256'][:12]}", "seed": d["meta"]["seed"],
                            "git_commit": d["meta"]["git"]["commit"], "result_file": spec["result"].removeprefix("results/"),
                            "status": "complete"})
        ledger.append(adm)
        after = ledger.read_rows()
        ledger.validate(after)
        run.result.update(
            canonical_keys_reproduced=len(check), primary_rows_rekeyed=len(fix), admissibility_rows_added=len(adm),
            before=before, after={"rows": len(after), "counted": sum(r["counts_toward_denominator"] == "1" for r in after)},
            counted_primary_configurations_after={c: sum(r["counts_toward_denominator"] == "1" and r["cipher"] == c and
                                                         r["method"].startswith("prereg_primary_") for r in after)
                                                  for c in ["Z13", "Z32"]},
            admissibility_rows_counted=sum(r["counts_toward_denominator"] == "1" for r in after if r["method"].startswith("admissibility_")),
            ledger_rows_appended=[r["trial_id"] for r in fix + adm])


if __name__ == "__main__":
    main()
