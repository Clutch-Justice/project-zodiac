"""Phase 8: run inside the replication worktree. Copies replicated results into results/phase8/replication/ and
extracts the ledger rows the replication appended. Never copies private/."""
from __future__ import annotations

import csv
import shutil
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))
from zodiac.runmeta import Run, load_config, parse_args  # noqa: E402


def main() -> None:
    args = parse_args()
    cfg = load_config(args.config)
    with Run("phase8_collect", args, cfg) as run:
        dest = ROOT / "results" / "phase8" / "replication"
        copied, missing = [], []
        for f in cfg["files"]:
            src = ROOT / f
            if not src.exists():
                missing.append(f)
                continue
            out = dest / Path(f).relative_to("results")
            out.parent.mkdir(parents=True, exist_ok=True)
            shutil.copyfile(src, out)
            copied.append(str(out.relative_to(ROOT)))
        rows = list(csv.reader(open(ROOT / "registers" / "trial_ledger.csv")))
        header, body = rows[0], rows[1:]
        new = body[cfg["original_ledger_rows"]:]
        with open(dest / "ledger_rows.csv", "w", newline="") as fh:
            w = csv.writer(fh)
            w.writerow(header)
            w.writerows(new)
        run.result.update(copied=copied, missing=missing, ledger_rows_appended_by_replication=len(new))


if __name__ == "__main__":
    main()
