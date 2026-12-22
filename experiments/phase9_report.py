"""Phase 9: generate reports/technical_report.md, reports/public_summary.md, reports/claims_ledger.csv and
results/phase9/classification.json from result files. Numbers enter only through claims (configs/phase9/claims.yaml).
Do not edit the outputs by hand."""
from __future__ import annotations

import csv
import json
import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))
from zodiac import phase9 as P  # noqa: E402
from zodiac.runmeta import Run, load_config, parse_args  # noqa: E402

PLACEHOLDER = re.compile(r"\{([A-Z][0-9]?-[0-9]+|[A-Z_]+(?::Z[0-9]+)?)(!?)\}")

MOVE_UP = {
    "Z13": [
        "Next level: COMPATIBLE BUT NONUNIQUE. It needs a compatibility test that first passes a power gate at Z13's "
        "length (as Amendment 4 did for Z32) and that Z13 then passes on every defensible reading.",
        "Evidence that could make that possible (HYPOTHESIS): more ciphertext shown, from the documents themselves, to "
        "use the same key; a constraint on the plaintext from an independent historical source (not from any proposed "
        "reading), preregistered before testing; first-generation images that settle the circled glyphs and the "
        "crosshair, which would remove readings but not by itself add power.",
    ],
    "Z32": [
        "Next level: COMPATIBLE BUT NONUNIQUE. It needs a compatibility test that first passes a power gate at Z32's "
        "length and that Z32 then passes on every defensible reading. The postscript crib and digit alphabet were "
        "tried and did not pass the gate (Amendment 4).",
        "Evidence that could make that possible (HYPOTHESIS): more ciphertext shown to use the same key; a constraint "
        "on the plaintext from an independent historical source, preregistered before testing; a first-generation copy "
        "of the postscript and of Z32 to settle the disputed glyphs. A map-based method is outside this project's scope "
        "under its safety rule and is a matter for the authorities, not public analysis.",
    ],
}


def main() -> None:
    args = parse_args()
    cfg = load_config(args.config)
    with Run("phase9_report", args, cfg) as run:
        C = P.build_claims(ROOT, load_config(ROOT / cfg["claims"])["claims"])
        audit = json.loads((ROOT / "results/phase7/audit.json").read_text())["result"]["claims"]
        cls = P.classify(C, audit)

        rows = ["| Cipher | Classification | Decision rule met | Compatible on every reading | More than one readable reading | Weaker-reading sensitivity |",
                "|---|---|---|---|---|---|"]
        for c, r in cls.items():
            i = r["inputs"]
            yn = lambda b: "yes" if b else "no"  # noqa: E731
            rows.append(f"| {c} | **{r['classification']}** | {yn(i['statistically_promising'])} | "
                        f"{yn(i['compatible_all_variants'])} | {yn(i['more_than_one_readable_reading'])} | "
                        f"{r['sensitivity_weak_compatibility_reading']} |")
        move = []
        for c, paras in MOVE_UP.items():
            move.append(f"**{c}** (now {cls[c]['classification']})\n")
            move += [f"- {p}" for p in paras]
            move.append("")
        extra = {"CLASSIFICATION_TABLE": "\n".join(rows), "MOVE_UP": "\n".join(move),
                 "WEAK:Z13": cls["Z13"]["sensitivity_weak_compatibility_reading"],
                 "WEAK:Z32": cls["Z32"]["sensitivity_weak_compatibility_reading"],
                 "CLASS:Z13": cls["Z13"]["classification"], "CLASS:Z32": cls["Z32"]["classification"]}

        used = {k: [] for k in C}
        for name, tmpl in cfg["templates"].items():
            text = (ROOT / tmpl).read_text()

            def sub(m, name=name):
                k = m.group(1)
                if k in C:                      # "{ID!}" records the claim as used without printing its value
                    used[k].append(name)
                    return "" if m.group(2) else C[k]["text"]
                if k in extra:
                    return extra[k]
                raise KeyError(f"unresolved placeholder {k} in {tmpl}")
            out = PLACEHOLDER.sub(sub, text)
            (ROOT / cfg["outputs"][name]).write_text(out)

        with open(ROOT / cfg["outputs"]["claims_ledger"], "w", newline="") as f:
            w = csv.writer(f)
            w.writerow(["claim_id", "label", "statement", "value", "source_file", "json_path", "reduce",
                        "producing_experiment", "producing_config", "result_git_commit", "used_in"])
            for k, c in C.items():
                w.writerow([k, c["label"], c["statement"], c["text"], ";".join(c["files"]),
                            json.dumps(c["path"]) if c["path"] else "", c["reduce"] or "",
                            c.get("experiment", "documented source"), c.get("config_file", ""), c.get("commit", ""),
                            ";".join(sorted(set(used[k])))])
        out = ROOT / cfg["outputs"]["classification"]
        out.parent.mkdir(parents=True, exist_ok=True)
        out.write_text(json.dumps({"classification": cls, "protocol": "configs/phase9/protocol.yaml"}, indent=1) + "\n")
        run.result.update({"classification": {c: r["classification"] for c, r in cls.items()},
                           "claims": len(C), "claims_unused": sorted(k for k, v in used.items() if not v)})


if __name__ == "__main__":
    main()
