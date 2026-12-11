"""Phase 0: re-run the prior AI package verbatim and diff its outputs against the shipped outputs.

The prior script is copied into a git-ignored work directory and executed there with the pinned
interpreter in isolated mode (-I). Its shipped outputs are compared field by field.
"""
from __future__ import annotations

import csv
import hashlib
import json
import shutil
import subprocess
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))
from zodiac import ledger  # noqa: E402
from zodiac.runmeta import ROOT, Run, load_config, now_iso, parse_args, sha256_file  # noqa: E402


def deep_diff(a, b, path="$", out=None, tol=0.0):
    out = [] if out is None else out
    if isinstance(a, dict) and isinstance(b, dict):
        for k in sorted(set(a) | set(b), key=str):
            if k not in a:
                out.append({"path": f"{path}.{k}", "shipped": "<absent>", "rerun": _short(b[k])})
            elif k not in b:
                out.append({"path": f"{path}.{k}", "shipped": _short(a[k]), "rerun": "<absent>"})
            else:
                deep_diff(a[k], b[k], f"{path}.{k}", out, tol)
    elif isinstance(a, list) and isinstance(b, list):
        if len(a) != len(b):
            out.append({"path": path, "shipped": f"list[{len(a)}]", "rerun": f"list[{len(b)}]"})
        for i, (x, y) in enumerate(zip(a, b)):
            deep_diff(x, y, f"{path}[{i}]", out, tol)
    elif isinstance(a, float) or isinstance(b, float):
        if not (isinstance(a, (int, float)) and isinstance(b, (int, float)) and abs(a - b) <= tol):
            out.append({"path": path, "shipped": a, "rerun": b})
    elif a != b:
        out.append({"path": path, "shipped": _short(a), "rerun": _short(b)})
    return out


def _short(x):
    s = json.dumps(x)
    return x if len(s) < 200 else s[:200] + "..."


def h(obj) -> str:
    return hashlib.sha256(json.dumps(obj, sort_keys=True).encode()).hexdigest()[:16]


def main() -> None:
    args = parse_args()
    cfg = load_config(args.config)
    prior = ROOT / cfg["prior_dir"]
    work = ROOT / cfg["work_dir"]
    with Run("phase0_prior_rerun", args, cfg) as run:
        R = run.result
        R["label"] = "OBSERVATION (audit of UNVERIFIED prior AI work)"
        R["prior_package_files"] = {p.name: sha256_file(p) for p in sorted(prior.iterdir()) if p.is_file()}
        R["files_referenced_but_absent"] = [f for f in ["ciphertexts.json"] if not (prior / f).exists()]

        if work.exists():
            shutil.rmtree(work)
        work.mkdir(parents=True)
        shutil.copy2(prior / cfg["prior_script"], work / cfg["prior_script"])
        proc = subprocess.run([sys.executable, "-I", str(work / cfg["prior_script"])],
                              cwd=work, capture_output=True, text=True)
        R["rerun_returncode"] = proc.returncode
        R["rerun_stderr_tail"] = proc.stderr[-2000:]
        if proc.returncode != 0:
            raise RuntimeError("prior script failed; see rerun_stderr_tail")

        comparisons = {}
        for name in cfg["compare_files"]:
            a, b = prior / name, work / name
            entry = {"shipped_sha256": sha256_file(a), "rerun_sha256": sha256_file(b)}
            entry["byte_identical"] = entry["shipped_sha256"] == entry["rerun_sha256"]
            if name.endswith(".json"):
                entry["differences"] = deep_diff(json.loads(a.read_text()), json.loads(b.read_text()))
            else:
                ra = list(csv.reader(a.open())); rb = list(csv.reader(b.open()))
                entry["differences"] = [{"row": i, "shipped": x, "rerun": y}
                                        for i, (x, y) in enumerate(zip(ra, rb)) if x != y]
                if len(ra) != len(rb):
                    entry["differences"].append({"row_count": [len(ra), len(rb)]})
            entry["n_differences"] = len(entry["differences"])
            comparisons[name] = entry
        R["comparisons"] = comparisons
        R["rerun_ciphertexts_sha256"] = sha256_file(work / "ciphertexts.json")

        # Ledger rows: operations in the prior script that act on target Z13.
        rerun = json.loads((work / "results.json").read_text())
        rows = []
        commit = run.meta["git"]["commit"]
        rel = str(run.out_path.relative_to(ROOT))
        lex_sha = rerun["lexical"]["canonical"]["lexicon_sha256"]
        trials = []
        for variant in rerun["lexical"]:
            trials.append(("lexical_pattern_search_1or2_words", variant, f"textblob_en_spelling:{lex_sha[:12]}",
                           h({"m": "lexical", "v": variant, "lex": lex_sha})))
        for label in rerun["z13_key_reuse"]:
            variant, key = label.rsplit("_", 1)
            trials.append((f"apply_published_{key}_key", variant, "none",
                           h({"m": "key_reuse", "v": variant, "k": key})))
        ts = now_iso()
        for i, (method, variant, corpus, ph) in enumerate(trials, 1):
            if cfg["ledger"]["log_prior_original_runs"]:
                rows.append(dict(trial_id=f"P0-PRIORAI-{i:03d}", timestamp="2026-12-10 (prior AI; time unknown)",
                                 phase="pre-0 (external)", cipher="Z13", method=method, parameters_hash=ph,
                                 transcription_variant=f"prior_ai:{variant}", corpus=corpus,
                                 seed=str(cfg["prior_hardcoded_seed"]), git_commit="n/a (outside repo)",
                                 result_file="sources/prior_ai/Research/results.json (git-ignored)",
                                 status="external_unpreregistered"))
            if cfg["ledger"]["log_rerun"]:
                rows.append(dict(trial_id=f"P0-RERUN-{commit[:7]}-{i:03d}", timestamp=ts, phase="0", cipher="Z13",
                                 method=method, parameters_hash=ph, transcription_variant=f"prior_ai:{variant}",
                                 corpus=corpus, seed=str(cfg["prior_hardcoded_seed"]), git_commit=commit,
                                 result_file=rel, status="audit_rerun_identical_config_unpreregistered"))
        existing = {r["trial_id"] for r in ledger.read_rows()}
        new = [r for r in rows if r["trial_id"] not in existing]
        ledger.append(new)
        R["ledger_rows_written"] = len(new)
        all_rows = ledger.read_rows()
        ledger.validate(all_rows)
        R["ledger_total_rows"] = len(all_rows)
        R["ledger_denominator"] = ledger.denominator(all_rows)
        R["ledger_rows_by_status"] = dict(sorted(__import__("collections").Counter(r["status"] for r in all_rows).items()))
        R["distinct_configurations_against_targets"] = len({t[3] for t in trials})


if __name__ == "__main__":
    main()
