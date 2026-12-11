"""Experiment harness.

Every experiment script calls `parse_args()` to get --seed and --config, then wraps its work in
`Run`, which records config hash, seed, git commit, start/end times and wall-clock duration, and
writes a JSON result into results/. Scripts must never write numbers anywhere else.
"""
from __future__ import annotations

import argparse
import datetime as _dt
import hashlib
import json
import platform
import subprocess
import sys
import time
from pathlib import Path
from typing import Any, Dict, Optional

import yaml

ROOT = Path(__file__).resolve().parents[2]
RESULTS = ROOT / "results"


def parse_args(argv=None) -> argparse.Namespace:
    p = argparse.ArgumentParser()
    p.add_argument("--seed", type=int, required=True)
    p.add_argument("--config", type=Path, required=True)
    return p.parse_args(argv)


def load_config(path: Path) -> Dict[str, Any]:
    with open(path) as f:
        return yaml.safe_load(f)


def config_hash(cfg: Dict[str, Any]) -> str:
    """sha256 of the canonical JSON serialisation of the parsed config."""
    canon = json.dumps(cfg, sort_keys=True, separators=(",", ":"), default=str)
    return hashlib.sha256(canon.encode()).hexdigest()


def sha256_file(path: Path) -> str:
    h = hashlib.sha256()
    with open(path, "rb") as f:
        for chunk in iter(lambda: f.read(1 << 20), b""):
            h.update(chunk)
    return h.hexdigest()


def git_commit() -> Dict[str, Any]:
    def _run(*args: str) -> str:
        return subprocess.run(["git", *args], cwd=ROOT, capture_output=True, text=True).stdout.strip()

    commit = _run("rev-parse", "HEAD") or "unknown"
    # Dirty = tracked code/config files modified. Outputs that experiments write during a run
    # (results/, reports/, registers/) are expected to change and are excluded.
    dirty = bool(_run("status", "--porcelain", "--untracked-files=no", "--", ".",
                      ":(exclude)registers", ":(exclude)results", ":(exclude)reports"))
    return {"commit": commit, "dirty": dirty}


def environment() -> Dict[str, Any]:
    import numpy

    return {
        "python": sys.version,
        "implementation": platform.python_implementation(),
        "platform": platform.platform(),
        "machine": platform.machine(),
        "numpy": numpy.__version__,
    }


def now_iso() -> str:
    return _dt.datetime.now(_dt.timezone.utc).isoformat(timespec="seconds")


class Run:
    """Context manager that times a run and writes its result JSON.

    Usage:
        with Run("phase0_x", args, cfg) as run:
            run.result["foo"] = 1
    """

    def __init__(self, name: str, args: argparse.Namespace, cfg: Dict[str, Any],
                 out_path: Optional[Path] = None):
        self.name = name
        self.seed = args.seed
        self.config_path = Path(args.config)
        self.cfg = cfg
        self.out_path = out_path or (RESULTS / cfg.get("output", f"{name}.json"))
        self.result: Dict[str, Any] = {}
        self.budget_s = float(cfg.get("budget_seconds", 1800))

    def __enter__(self) -> "Run":
        self._t0 = time.monotonic()
        self.meta = {
            "experiment": self.name,
            "config_file": str(self.config_path),
            "config_hash": config_hash(self.cfg),
            "seed": self.seed,
            "git": git_commit(),
            "start_utc": now_iso(),
            "budget_seconds": self.budget_s,
        }
        return self

    def over_budget(self) -> bool:
        return (time.monotonic() - self._t0) > self.budget_s

    def __exit__(self, exc_type, exc, tb) -> bool:
        dur = time.monotonic() - self._t0
        self.meta.update(end_utc=now_iso(), wall_clock_seconds=round(dur, 3),
                         status=("error" if exc_type else ("incomplete_over_budget" if dur > self.budget_s else "complete")))
        if exc_type:
            self.meta["error"] = f"{exc_type.__name__}: {exc}"
        self.out_path.parent.mkdir(parents=True, exist_ok=True)
        payload = {"meta": self.meta, "config": self.cfg, "result": self.result}
        self.out_path.write_text(json.dumps(payload, indent=2, sort_keys=False, default=_json_default) + "\n")
        try:
            shown = self.out_path.relative_to(ROOT)
        except ValueError:
            shown = self.out_path
        print(f"[{self.name}] wrote {shown} status={self.meta['status']} t={dur:.1f}s")
        return False


def _json_default(o: Any):
    try:
        import numpy as np

        if isinstance(o, np.integer):
            return int(o)
        if isinstance(o, np.floating):
            return float(o)
        if isinstance(o, np.ndarray):
            return o.tolist()
    except ImportError:  # pragma: no cover
        pass
    if isinstance(o, (set, tuple)):
        return list(o)
    if isinstance(o, Path):
        return str(o)
    raise TypeError(f"not JSON serialisable: {type(o)}")
