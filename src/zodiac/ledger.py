"""Append-only trial ledger (registers/trial_ledger.csv).

Every execution of a configuration against a target (Z13, Z32) gets one row, whether or not it
produced anything, so the ledger stays fully traceable. A configuration is identified by
(cipher, parameters_hash). Only the FIRST row for a configuration has counts_toward_denominator = 1;
identical re-runs (audits, replications) are logged with 0, because re-running the same
configuration is not a new comparison. The multiple-comparison denominator is `denominator()`.
"""
from __future__ import annotations

import csv
import os
from pathlib import Path
from typing import Dict, List, Set, Tuple

from .runmeta import ROOT

LEDGER = ROOT / "registers" / "trial_ledger.csv"
FIELDS = ["trial_id", "timestamp", "phase", "cipher", "method", "parameters_hash",
          "transcription_variant", "corpus", "seed", "git_commit", "result_file", "status",
          "counts_toward_denominator"]


def read_rows(path: Path = LEDGER) -> List[Dict[str, str]]:
    with open(path, newline="") as f:
        return list(csv.DictReader(f))


def _config_key(r: Dict[str, str]) -> Tuple[str, str]:
    return (r["cipher"], r["parameters_hash"])


def counted_configs(rows: List[Dict[str, str]]) -> Set[Tuple[str, str]]:
    return {_config_key(r) for r in rows if r.get("counts_toward_denominator") == "1"}


def denominator(rows: List[Dict[str, str]]) -> int:
    """Number of distinct configurations run against targets (the multiple-comparison denominator)."""
    return sum(r["counts_toward_denominator"] == "1" for r in rows)


def validate(rows: List[Dict[str, str]]) -> None:
    """Each distinct configuration must be counted exactly once."""
    seen: Set[Tuple[str, str]] = set()
    for r in rows:
        k = _config_key(r)
        flag = r.get("counts_toward_denominator")
        if flag not in ("0", "1"):
            raise ValueError(f"{r['trial_id']}: counts_toward_denominator must be 0 or 1")
        if flag == "1" and k in seen:
            raise ValueError(f"{r['trial_id']}: configuration {k} already counted")
        if flag == "0" and k not in seen:
            raise ValueError(f"{r['trial_id']}: first run of configuration {k} must count")
        seen.add(k)


def append(rows: List[Dict[str, str]], path: Path = LEDGER) -> None:
    """Append rows. counts_toward_denominator is computed if absent and checked if present."""
    existing = read_rows(path)
    ids = {r["trial_id"] for r in existing}
    # Phase 8 replication (configs/phase8/protocol.yaml, note of 2026-12-20): a re-run of an existing configuration
    # gets a distinct trial_id via this suffix; it still counts 0 toward the denominator (same configuration).
    suffix = os.environ.get("ZODIAC_TRIAL_ID_SUFFIX", "")
    if suffix:
        rows = [{**r, "trial_id": r["trial_id"] + suffix} for r in rows]
    counted = counted_configs(existing)
    out = []
    for r in rows:
        r = dict(r)
        if r.get("trial_id") in ids:
            raise ValueError(f"duplicate trial_id {r['trial_id']}; ledger is append-only")
        missing = set(FIELDS) - set(r) - {"counts_toward_denominator"}
        if missing:
            raise ValueError(f"ledger row missing {missing}")
        expected = "0" if _config_key(r) in counted else "1"
        given = r.get("counts_toward_denominator")
        if given is not None and str(given) != expected:
            raise ValueError(f"{r['trial_id']}: counts_toward_denominator={given}, expected {expected}")
        r["counts_toward_denominator"] = expected
        counted.add(_config_key(r))
        ids.add(r["trial_id"])
        out.append(r)
    with open(path, "a", newline="") as f:
        w = csv.DictWriter(f, fieldnames=FIELDS)
        for r in out:
            w.writerow({k: r[k] for k in FIELDS})


def add_denominator_column(path: Path = LEDGER) -> int:
    """One-off schema migration (2026-12-10): add counts_toward_denominator to an existing ledger.

    Rows keep their order; the first row of each configuration gets 1, later identical ones 0.
    Returns the number of rows migrated. Refuses to run twice.
    """
    with open(path, newline="") as f:
        reader = csv.DictReader(f)
        if "counts_toward_denominator" in (reader.fieldnames or []):
            raise ValueError("ledger already has counts_toward_denominator")
        rows = list(reader)
    seen: Set[Tuple[str, str]] = set()
    for r in rows:
        k = _config_key(r)
        r["counts_toward_denominator"] = "0" if k in seen else "1"
        seen.add(k)
    validate(rows)
    with open(path, "w", newline="") as f:
        w = csv.DictWriter(f, fieldnames=FIELDS)
        w.writeheader()
        w.writerows(rows)
    return len(rows)
