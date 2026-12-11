"""Record Python version, OS and pinned package versions to results/environment.json."""
from __future__ import annotations

import subprocess
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))
from zodiac.runmeta import ROOT, Run, environment, load_config, parse_args  # noqa: E402


def main() -> None:
    args = parse_args()
    cfg = load_config(args.config)
    with Run("env_record", args, cfg) as run:
        run.result["environment"] = environment()
        freeze = subprocess.run([sys.executable, "-m", "pip", "freeze"], capture_output=True, text=True).stdout
        run.result["pip_freeze"] = sorted(freeze.split())
        req = (ROOT / "requirements.txt").read_text().split()
        run.result["requirements_match_freeze"] = sorted(req) == run.result["pip_freeze"]
        run.result["notes"] = cfg.get("notes", [])


if __name__ == "__main__":
    main()
