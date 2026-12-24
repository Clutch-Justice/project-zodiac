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
        "**CONCLUSION.** Next level: COMPATIBLE BUT NONUNIQUE. Under the Phase 9 protocol it is closed at the current "
        "trial count: no data could pass the compatibility test (section 7). Reopening it needs a dated amendment "
        "with at least {P5-26} control replicates per family ({P5-28} were run), and, to mean anything, a compatibility "
        "test that first passes a power gate at Z13's length (as Amendment 4 required for Z32) and that Z13 then "
        "passes on every defensible reading. More replicates alone would reopen the test without giving it power.",
        "**HYPOTHESIS.** Evidence that could make that possible: more ciphertext shown, from the documents themselves, "
        "to use the same key; a constraint on the plaintext from an independent historical source (not from any "
        "proposed reading), preregistered before testing; first-generation images that settle the circled glyphs and "
        "the crosshair, which would remove readings but not by itself add power.",
    ],
    "Z32": [
        "**CONCLUSION.** Next level: COMPATIBLE BUT NONUNIQUE. Under the Phase 9 protocol it is closed at the current "
        "trial count: no data could pass the compatibility test (section 7). Reopening it needs a dated amendment "
        "with at least {P5-27} control replicates per family ({P5-29} were run), and a compatibility test that first "
        "passes a power gate at Z32's length and that Z32 then passes on every defensible reading. The postscript "
        "crib and digit alphabet were tried and did not pass the gate (Amendment 4).",
        "**HYPOTHESIS.** Evidence that could make that possible: more ciphertext shown to use the same key; a "
        "constraint on the plaintext from an independent historical source, preregistered before testing; a "
        "first-generation copy of the postscript and of Z32 to settle the disputed glyphs. A map-based method is "
        "outside this project's scope under its safety rule and is a matter for the authorities, not public analysis.",
    ],
}


def render(cfg):
    """Build claims, classification and the rendered outputs. Returns (C, cls, texts, used, literals) where literals
    is every piece of fixed text (templates and inserted blocks) with claim placeholders removed, for the checks."""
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
        move.append(f"**CONCLUSION.** **{c}** is now {cls[c]['classification']}.\n")
        move += [f"- {p}" for p in paras]
        move.append("")
    extra = {"CLASSIFICATION_TABLE": "\n".join(rows), "MOVE_UP": "\n".join(move),
             "WEAK:Z13": cls["Z13"]["sensitivity_weak_compatibility_reading"],
             "WEAK:Z32": cls["Z32"]["sensitivity_weak_compatibility_reading"],
             "CLASS:Z13": cls["Z13"]["classification"], "CLASS:Z32": cls["Z32"]["classification"]}
    used = {k: [] for k in C}
    texts, literals = {}, {}
    for name, tmpl in cfg["templates"].items():
        text = (ROOT / tmpl).read_text()

        def expand(m):                      # inserted blocks first, so their own claim placeholders are resolved below
            return extra[m.group(1)] if m.group(1) in extra else m.group(0)

        def sub(m, name=name):
            k = m.group(1)
            if k in C:                      # "{ID!}" records the claim as used without printing its value
                used[k].append(name)
                return "" if m.group(2) else C[k]["text"]
            raise KeyError(f"unresolved placeholder {k} in {tmpl}")
        full = PLACEHOLDER.sub(expand, text)
        literals[name] = PLACEHOLDER.sub(" ", full)
        texts[name] = PLACEHOLDER.sub(sub, full)
    return C, cls, texts, used, literals


def main() -> None:
    args = parse_args()
    cfg = load_config(args.config)
    with Run("phase9_report", args, cfg) as run:
        C, cls, texts, used, _ = render(cfg)
        for name, out in texts.items():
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
