"""Reproduce the Phase 0 ledger migration from committed code (first-review finding R-14; second review F-12).
Works in a temporary directory outside the repository; changes nothing in it."""
from __future__ import annotations

import hashlib
import io
import json
import subprocess
import sys
import tarfile
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))
from zodiac.runmeta import Run, load_config, parse_args  # noqa: E402


def git(*a):
    return subprocess.run(["git", "-C", str(ROOT), *a], check=True, capture_output=True).stdout


def main() -> None:
    args = parse_args()
    cfg = load_config(args.config)
    with Run("phase9_r14_reproduce", args, cfg) as run:
        rec = json.loads((ROOT / cfg["recorded_result"]).read_text())
        with tempfile.TemporaryDirectory() as tmp:
            t = Path(tmp)
            tarfile.open(fileobj=io.BytesIO(git("archive", cfg["code_commit"]))).extractall(t, filter="data")
            before = git("show", f"{cfg['ledger_commit']}:{cfg['ledger']}")
            (t / cfg["ledger"]).write_bytes(before)
            p = subprocess.run([sys.executable, cfg["script"], "--seed", "0", "--config", cfg["script_config"]],
                               cwd=t, capture_output=True, text=True)
            after = (t / cfg["ledger"]).read_bytes()
            new = json.loads((t / cfg["recorded_result"]).read_text())["result"] if p.returncode == 0 else {}
        r = rec["result"]
        out = {"recorded_run_git": rec["meta"]["git"], "returncode": p.returncode,
               "ledger_sha256_before": hashlib.sha256(before).hexdigest(),
               "ledger_sha256_after": hashlib.sha256(after).hexdigest(),
               "rows_migrated": new.get("rows_migrated"), "denominator_after": new.get("denominator_after"),
               "recorded": {k: r[k] for k in ("ledger_sha256_before", "rows_migrated", "ledger_sha256_after", "denominator_after")}}
        out["reproduced_exactly"] = bool(p.returncode == 0 and all(out[k] == out["recorded"][k] for k in out["recorded"]))
        run.result.update(out)


if __name__ == "__main__":
    main()
