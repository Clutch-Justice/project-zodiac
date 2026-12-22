"""Phase 9 checks on the generated outputs (configs/phase9/protocol.yaml, 'checks'). Any failure sets status to
error so the phase stops."""
from __future__ import annotations

import csv
import json
import re
import sys
from pathlib import Path

import yaml

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))
from zodiac.runmeta import Run, load_config, parse_args  # noqa: E402

NUM = re.compile(r"\d+(?:\.\d+)?")
# Tokens whose digits are names, not quantities: file paths in backticks, claim/finding/hypothesis IDs, cipher names,
# phase/amendment/section/step numbers, control family and test names, numbered-list markers.
STRIP = [r"`[^`]*`", r"\b(?:PC|H|R|P8-REP|P\d|A\d|D|L)-\d+\b", r"\bZ(?:13|32|340|408)\b",
         r"\b(?:Phase|Phases|phase|Amendment|amendment|section|sections|step|Step)s? \d+(?:\s*(?:-|to|and|,)\s*\d+)*",
         r"\b[CS]\d+m?\b", r"\bA\d\b", r"^\s*\d+\.\s", r"^#+\s*\d+\.", r"\bE\d\b"]
LOCATION = [r"\d\s*°", r"\b\d+\s*(?:miles?|mi|km|kilomet\w*|feet|ft|yards?)\b",
            r"\b\d{1,3}\.\d{3,}\s*[NSEW]\b", r"-?\d{1,3}\.\d{3,}\s*,\s*-?\d{1,3}\.\d{3,}", r"\b[NS]\s*\d+\s*[EW]\b", r"\bbearing\b.*\d", r"\blatitude\b|\blongitude\b"]
FORBIDDEN = re.compile(r"\b(breakthrough|cracked|solved)\b", re.I)
FORBIDDEN_OK = re.compile(r"DEMONSTRABLY SOLVED|\bunsolved\b", re.I)


def private_strings():
    out = set()

    def walk(o, force=False):
        if isinstance(o, dict):
            for v in o.values():
                walk(v)
        elif isinstance(o, list):
            for v in o:
                walk(v)
        elif isinstance(o, str) and (force or re.fullmatch(r"[A-Z][A-Z \-'.,]*", o)):
            # plaintext-like strings only (solver outputs and claimed readings are upper case); prose notes in the
            # private files would otherwise collide with ordinary English phrases
            s = re.sub(r"[^A-Z]", "", o.upper())
            if len(s) >= 8 and re.fullmatch(r"[A-Z]+", s):
                out.add(s)
    for p in (ROOT / "private").rglob("*"):
        if p.suffix == ".json":
            walk(json.loads(p.read_text()))
        elif p.suffix in (".yaml", ".yml"):
            walk(yaml.safe_load(p.read_text()))
    for r in csv.DictReader(open(ROOT / "registers/prior_claims.csv")):
        walk(r["plaintext"], force=True)
    return out


def main() -> None:
    args = parse_args()
    cfg = load_config(args.config)
    with Run("phase9_checks", args, cfg) as run:
        ledger = list(csv.DictReader(open(ROOT / cfg["claims_ledger"])))
        allowed = {n for r in ledger for n in NUM.findall(r["value"])}
        names = set()
        for r in csv.DictReader(open(ROOT / "registers/prior_claims.csv")):
            for part in re.split(r"[^A-Za-zÀ-ÿ'\-]+", r["claimant"]):
                if len(part) >= 4 and part[0].isupper():
                    names.add(part)
        secrets = private_strings()
        problems = []
        for name, path in cfg["outputs"].items():
            text = (ROOT / path).read_text()
            if "{" in re.sub(r"`[^`]*`", "", text):
                problems.append(f"{name}: unresolved brace")
            stripped = text
            for pat in STRIP:
                stripped = re.sub(pat, " ", stripped, flags=re.M)
            for n in NUM.findall(stripped):
                if n not in allowed:
                    problems.append(f"{name}: number {n} not traceable to a claim")
            letters = re.sub(r"[^A-Z]", "", text.upper())
            for s in secrets:
                if s in letters:
                    problems.append(f"{name}: contains a private/claimed plaintext string ({len(s)} letters)")
            for pat in LOCATION:
                if re.search(pat, text, re.I):
                    problems.append(f"{name}: location-like pattern {pat}")
            for m in FORBIDDEN.finditer(FORBIDDEN_OK.sub(" ", text)):
                problems.append(f"{name}: forbidden word '{m.group(0)}'")
            if name == "public_summary":
                words = len(re.findall(r"\S+", text))
                run.result["public_summary_words"] = words
                if words >= cfg["public_summary_max_words"]:
                    problems.append(f"public summary has {words} words")
                for nm in names:
                    if re.search(rf"\b{re.escape(nm)}\b", text):
                        problems.append(f"public summary names a claimant ({nm[:1]}…)")
        run.result.update({"problems": problems, "passed": not problems, "private_strings_checked": len(secrets),
                           "claimant_name_parts_checked": len(names), "allowed_numbers": len(allowed)})
        if problems:
            raise SystemExit("Phase 9 checks failed:\n" + "\n".join(problems))


if __name__ == "__main__":
    main()
