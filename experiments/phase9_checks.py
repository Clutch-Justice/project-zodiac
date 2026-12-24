"""Phase 9 checks on the generated outputs (configs/phase9/protocol.yaml, 'checks', as amended by its dated note of
2026-12-24 after the second review, finding F-07). Any failure sets status to error so the phase stops."""
from __future__ import annotations

import csv
import json
import re
import sys
from pathlib import Path

import yaml

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))
sys.path.insert(0, str(ROOT / "experiments"))
from zodiac.runmeta import Run, load_config, parse_args  # noqa: E402
import phase9_report as REP  # noqa: E402

# Digits allowed in FIXED text (templates and inserted blocks, with claim placeholders removed): file paths in
# backticks, finding/hypothesis/claim IDs, cipher names, phase/amendment/section/step numbers, control and test names,
# numbered-list and heading markers. Every other number in an output must enter through a claim placeholder.
STRIP = [r"`[^`]*`", r"\b(?:PC|H|R|F|P8-REP)-\d+\b", r"\bZ(?:13|32|340|408)\b",
         r"\b(?:Phase|Phases|phase|Amendment|amendment|section|sections|step|Step)s? \d+(?:\s*(?:-|to|and|,)\s*\d+)*",
         r"\b[CSKE]\d+m?\b", r"^\s*\d+\.\s", r"^#+\s*\d+\."]
NUMWORD = r"(?:two|three|four|five|six|seven|eight|nine|ten|eleven|twelve|dozens?|hundreds?|thousands?|millions?)"
UNITS = r"(?:miles?|mi|km|kilomet\w*|met(?:er|re)s?|feet|foot|ft|yards?|inch(?:es)?|radians?|degrees?)"
LOCATION = [r"\d\s*°", rf"(?:\d|\b{NUMWORD})\s*-?\s*{UNITS}\b", rf"\b{UNITS}\s+(?:of\s+)?(?:\d|{NUMWORD}\b)",
            r"\b\d{1,3}\.\d{3,}\s*[NSEW]\b", r"-?\d{1,3}\.\d{3,}\s*,\s*-?\d{1,3}\.\d{3,}", r"\b[NS]\s*\d+\s*[EW]\b",
            r"\bbearings?\b", r"\blatitude\b|\blongitude\b|\bcoordinates?\b|\bazimuth\b"]
FORBIDDEN = re.compile(r"\b(breakthrough|cracked|solved)\b", re.I)
FORBIDDEN_OK = re.compile(r"DEMONSTRABLY SOLVED|\b[Uu]nsolved\b")      # the level name must be in capitals
LABELS = re.compile(r"\b(DOCUMENTED FACT|OBSERVATION|ASSUMPTION|HYPOTHESIS|CONCLUSION)\b")


def letters(s: str) -> str:
    return re.sub(r"[^A-Z]", "", s.upper())


def private_strings():
    """(claims, solver): letter strings of claimed readings and of solver outputs held in private/."""
    claims, solver = set(), set()

    def walk(o, into):
        if isinstance(o, dict):
            for v in o.values():
                walk(v, into)
        elif isinstance(o, list):
            for v in o:
                walk(v, into)
        elif isinstance(o, str) and not re.search(r"[a-z]{2,}\s+[a-z]{2,}", o) and "/" not in o and "|" not in o:
            # a reading in any case, with or without separators or '?' marks; prose notes (two lower-case words
            # in a row) and file or configuration names are not readings
            for run in re.split(r"[^A-Za-z \-'.,]+", o):
                s = letters(run)
                if len(s) >= 8:
                    into.add(s)
    for p in sorted((ROOT / "private").rglob("*")):
        into = claims if "phase7" in p.parts else solver
        if p.suffix == ".json":
            walk(json.loads(p.read_text()), into)
        elif p.suffix in (".yaml", ".yml"):
            walk(yaml.safe_load(p.read_text()), into)
        elif p.is_file() and p.suffix in (".txt", ".md", ".csv"):
            walk(re.findall(r"[A-Z][A-Z \-'.,]{7,}", p.read_text()), into)
    for r in csv.DictReader(open(ROOT / "registers/prior_claims.csv")):
        walk(r["plaintext"], claims)
    return claims, solver


def grams(strings, n):
    return {s[i:i + n] for s in strings for i in range(len(s) - n + 1)}


def units(text):
    """(kind, text, section) for every paragraph and list item; headings, tables and the italic header are skipped."""
    out, section = [], ""
    for block in re.split(r"\n\s*\n", text):
        lines = [ln for ln in block.split("\n") if ln.strip()]
        if not lines:
            continue
        if lines[0].startswith("#"):
            section = lines[0]
            continue
        if lines[0].startswith("|") or (block.strip().startswith("*") and not block.strip().startswith("**")):
            continue
        cur = None
        for ln in lines:
            if re.match(r"\s*(?:-|\d+\.)\s", ln):
                cur = ["item", ln, section]
                out.append(cur)
            elif cur is not None and cur[0] == "item":
                cur[1] += " " + ln
            else:
                cur = ["para", ln, section]
                out.append(cur)
    return out


def main() -> None:
    args = parse_args()
    cfg = load_config(args.config)
    with Run("phase9_checks", args, cfg) as run:
        C, _, rendered, _, literals = REP.render(load_config(ROOT / cfg["report_config"]))
        names = set()
        for r in csv.DictReader(open(ROOT / "registers/prior_claims.csv")):
            for part in re.split(r"[^A-Za-zÀ-ÿ'\-]+", r["claimant"]):
                if len(part) >= 4 and part[0].isupper():
                    names.add(part)
        claims, solver = private_strings()
        g_claim, g_solver = grams(claims, cfg["claim_min_run"]), grams(solver, cfg["solver_min_run"])
        g_proto = grams(claims | solver, 8)       # the protocol's original 8-letter rule, measured for the dated note
        allow_nw = sorted(cfg["number_word_allow"], key=len, reverse=True)
        problems, measured = [], {}
        for name, path in cfg["outputs"].items():
            text = (ROOT / path).read_text()
            if text != rendered[name]:
                problems.append(f"{name}: file differs from the text rendered from template and claims (hand edit or stale)")
            if "{" in re.sub(r"`[^`]*`", "", text):
                problems.append(f"{name}: unresolved brace")
            # numbers: fixed text may hold no digits outside the listed contexts, so every number is a claim value
            lit = literals[name]
            for pat in STRIP:
                lit = re.sub(pat, " ", lit, flags=re.M)
            for n in sorted(set(re.findall(r"\d+(?:\.\d+)?", lit))):
                problems.append(f"{name}: number {n} in fixed text (not a claim)")
            nw = literals[name]
            for ph in allow_nw:
                nw = nw.replace(ph, " ")
            for m in re.finditer(rf"\b{NUMWORD}\b", nw, re.I):
                problems.append(f"{name}: number word '{m.group(0)}' in fixed text is not on the allow-list")
            # private strings
            L = letters(text)
            hits8 = sum(L[i:i + 8] in g_proto for i in range(len(L) - 7))
            measured[name] = {"runs_matching_original_8_letter_rule": hits8}
            n1, n2 = cfg["claim_min_run"], cfg["solver_min_run"]
            if any(L[i:i + n1] in g_claim for i in range(len(L) - n1 + 1)):
                problems.append(f"{name}: contains {n1}+ letters of a claimed reading")
            if any(L[i:i + n2] in g_solver for i in range(len(L) - n2 + 1)) or any(s in L for s in solver):
                problems.append(f"{name}: contains a private solver reading, or {n2}+ letters of one")
            # locations, places, directions
            for pat in LOCATION:
                if re.search(pat, text, re.I):
                    problems.append(f"{name}: location-like pattern {pat}")
            for w in cfg["place_words"]:
                if re.search(rf"\b{re.escape(w)}s?\b", text, re.I):
                    problems.append(f"{name}: place or direction word '{w}'")
            for m in FORBIDDEN.finditer(FORBIDDEN_OK.sub(" ", text)):
                problems.append(f"{name}: forbidden word '{m.group(0)}'")
            # labels: every paragraph carries one; a list item may take it from a labelled lead-in ending in a colon
            lead = None
            for kind, body, section in units(text):
                if kind == "para":
                    lead = (section, body) if LABELS.search(body) and body.rstrip().endswith(":") else None
                    if not LABELS.search(body):
                        problems.append(f"{name}: unlabelled paragraph: {body[:60]!r}")
                elif not LABELS.search(body) and not (lead and lead[0] == section):
                    problems.append(f"{name}: unlabelled list item: {body[:60]!r}")
            if name == "public_summary":
                words = len(re.findall(r"\S+", text))
                run.result["public_summary_words"] = words
                if words >= cfg["public_summary_max_words"]:
                    problems.append(f"public summary has {words} words")
                for nm in names:
                    if re.search(rf"\b{re.escape(nm)}\b", text, re.I):
                        problems.append(f"public summary names a claimant ({nm[:1]}…)")
                body = re.sub(r"`[^`]*`", " ", text)
                for m in re.finditer(r"(?<=[a-z0-9,;] )([A-Z][a-z]+)\b", body):
                    if m.group(1) not in cfg["public_proper_allow"]:
                        problems.append(f"public summary: capitalised word in mid-sentence, possibly a name ({m.group(1)[:1]}…, {len(m.group(1))} letters)")
        run.result.update({"problems": problems, "passed": not problems, "claims": len(C),
                           "claimed_readings_checked": len(claims), "solver_readings_checked": len(solver),
                           "claimant_name_parts_checked": len(names), "original_8_letter_rule": measured})
        if problems:
            raise SystemExit("Phase 9 checks failed:\n" + "\n".join(problems))


if __name__ == "__main__":
    main()
