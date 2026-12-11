"""One-off migration (2026-12-10): add counts_toward_denominator to registers/trial_ledger.csv.

Identical re-runs of a configuration are kept for traceability but counted once in the
multiple-comparison denominator. See zodiac.ledger.add_denominator_column.
"""
from __future__ import annotations

import sys
from collections import Counter
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))
from zodiac import ledger  # noqa: E402
from zodiac.runmeta import Run, load_config, parse_args, sha256_file  # noqa: E402


def main() -> None:
    args = parse_args()
    cfg = load_config(args.config)
    with Run("ledger_migrate_denominator", args, cfg) as run:
        run.result["ledger_sha256_before"] = sha256_file(ledger.LEDGER)
        run.result["rows_migrated"] = ledger.add_denominator_column()
        rows = ledger.read_rows()
        run.result["ledger_sha256_after"] = sha256_file(ledger.LEDGER)
        run.result["denominator_after"] = ledger.denominator(rows)
        run.result["flags_by_status"] = {f"{s}|{c}": n for (s, c), n in sorted(Counter(
            (r["status"], r["counts_toward_denominator"]) for r in rows).items())}


if __name__ == "__main__":
    main()
