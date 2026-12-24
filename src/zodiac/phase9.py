"""Phase 9 helpers: resolve claims from result files, format them, and classify each cipher by the frozen rules in
configs/phase9/protocol.yaml. Nothing here types a number; every value is read from a file."""
from __future__ import annotations

import csv
import json
from pathlib import Path
from typing import Any, Dict, List

LEVELS = ["INSUFFICIENT EVIDENCE", "COMPATIBLE BUT NONUNIQUE", "STATISTICALLY PROMISING",
          "INDEPENDENTLY CORROBORATED", "DEMONSTRABLY SOLVED"]


def resolve(obj: Any, path: List[Any]) -> List[Any]:
    if not path:
        return [obj]
    k, rest = path[0], path[1:]
    if isinstance(k, int):
        return resolve(obj[k], rest) if isinstance(obj, list) and -len(obj) <= k < len(obj) else []
    if not isinstance(obj, dict):
        return []
    if k == "*":
        return [v for key in obj for v in resolve(obj[key], rest)]
    if isinstance(k, str) and k.startswith("~"):
        return [v for key in obj if key.startswith(k[1:]) for v in resolve(obj[key], rest)]
    return resolve(obj[k], rest) if k in obj else []


def reduce_vals(vals: List[Any], how: str | None) -> Any:
    if how is None or how == "first":
        return vals[0]
    if how in ("min", "max"):                  # a missing (null) entry is not a value
        vals = [v for v in vals if v is not None]
        return min(vals) if how == "min" else max(vals)
    if how == "all":
        return all(vals)
    if how == "any":
        return any(vals)
    if how == "len":
        return sum(len(v) for v in vals) if len(vals) > 1 else len(vals[0])
    if how == "count":
        out: Dict[str, int] = {}
        for v in vals:
            out[str(v)] = out.get(str(v), 0) + 1
        return dict(sorted(out.items()))
    raise ValueError(how)


def fmt(v: Any, how: str) -> str:
    if how == "int":
        return str(int(v))
    if how == "yesno":
        return "yes" if v else "no"
    if how == "g3":
        v = float(v)
        if v == 0:
            return "0"
        return f"{v:.2g}" if abs(v) < 0.001 else f"{v:.3g}"
    if how == "pct":
        x = float(v) * 100
        if x == 0:
            return "0%"
        return (f"{x:.2g}" if x < 1 else f"{x:.3g}") + "%"
    if how == "raw":
        if isinstance(v, dict):
            return "; ".join(f"{k}: {n}" for k, n in v.items())
        return str(v)
    raise ValueError(how)


def build_claims(root: Path, spec: List[Dict]) -> Dict[str, Dict]:
    out: Dict[str, Dict] = {}
    for c in spec:
        meta: Dict[str, Any] = {}
        if "source" in c:                      # documented fact: value given, source named
            val, files = c["value"], [c["source"]]
        elif "csv" in c:
            rows = list(csv.DictReader(open(root / c["file"])))
            if c["csv"] == "rows":
                val = len(rows)
            else:
                col, want = c["csv"]["count_where"]
                val = sum(r[col] == want for r in rows)
            files = [c["file"]]
            meta = {"experiment": "append-only register", "config_file": "", "commit": ""}
        else:
            d = json.loads((root / c["file"]).read_text())
            vals = resolve(d["result"], c["path"])
            if not vals:
                raise KeyError(f"{c['id']}: nothing at {c['path']} in {c['file']}")
            val = reduce_vals(vals, c.get("reduce"))
            files = [c["file"]]
            m = d.get("meta", {})
            meta = {"experiment": m.get("experiment", ""), "config_file": m.get("config_file", ""),
                    "commit": (m.get("git") or {}).get("commit", "")[:12]}
        out[c["id"]] = {"id": c["id"], "label": c["label"], "statement": c["statement"], "value": val,
                        "text": fmt(val, c["fmt"]), "files": files, "path": c.get("path"),
                        "reduce": c.get("reduce"), **meta}
    return out


def classify(C: Dict[str, Dict], audit_claims: Dict[str, Dict]) -> Dict[str, Dict]:
    """Frozen rules of configs/phase9/protocol.yaml, evaluated top-down."""
    res = {}
    for cipher, sp, compat, s_test, mmax in (("Z13", "P5-1", "P5-9", "P5-13", "P5-16"),
                                             ("Z32", "P5-2", "P5-10", "P5-14", "P5-18")):
        promising = bool(C[sp]["value"])
        compatible = bool(C[compat]["value"])
        nonunique = C[mmax]["value"] > 1
        corroboration_recorded = False          # no result file records independent corroboration
        if promising and corroboration_recorded:
            level = "INDEPENDENTLY CORROBORATED"
        elif promising:
            level = "STATISTICALLY PROMISING"
        elif compatible and nonunique:
            level = "COMPATIBLE BUT NONUNIQUE"
        else:
            level = "INSUFFICIENT EVIDENCE"
        weak_ok = (not C[s_test]["value"]) and (
            nonunique or any(a["cipher"] == cipher and a["classification"] == "VALID_BUT_NONUNIQUE"
                             for a in audit_claims.values()))
        weak_level = level if LEVELS.index(level) >= 1 else ("COMPATIBLE BUT NONUNIQUE" if weak_ok else level)
        res[cipher] = {"classification": level,
                       "inputs": {"statistically_promising": promising, "compatible_all_variants": compatible,
                                  "more_than_one_readable_reading": nonunique,
                                  "structural_test_falsified": bool(C[s_test]["value"]),
                                  "independent_corroboration_recorded": corroboration_recorded},
                       "sensitivity_weak_compatibility_reading": weak_level}
    return res
