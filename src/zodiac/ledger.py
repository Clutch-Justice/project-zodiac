"""Append-only trial ledger (registers/trial_ledger.csv).

Every configuration run against a target (Z13, Z32) gets one row, whether or not it produced
anything. The row count is the denominator for multiple-comparison correction.
"""
from __future__ import annotations

import csv
from pathlib import Path
from typing import Dict, List

from .runmeta import ROOT

LEDGER = ROOT / "registers" / "trial_ledger.csv"
FIELDS = ["trial_id", "timestamp", "phase", "cipher", "method", "parameters_hash",
          "transcription_variant", "corpus", "seed", "git_commit", "result_file", "status"]


def read_rows(path: Path = LEDGER) -> List[Dict[str, str]]:
    with open(path, newline="") as f:
        return list(csv.DictReader(f))


def append(rows: List[Dict[str, str]], path: Path = LEDGER) -> None:
    existing = read_rows(path)
    ids = {r["trial_id"] for r in existing}
    with open(path, "a", newline="") as f:
        w = csv.DictWriter(f, fieldnames=FIELDS)
        for r in rows:
            if r["trial_id"] in ids:
                raise ValueError(f"duplicate trial_id {r['trial_id']}; ledger is append-only")
            missing = set(FIELDS) - set(r)
            if missing:
                raise ValueError(f"ledger row missing {missing}")
            w.writerow({k: r[k] for k in FIELDS})
            ids.add(r["trial_id"])
