"""Phase 8: compare every replicated result with the original under configs/phase8/protocol.yaml."""
from __future__ import annotations

import json
import math
import re
import sys
from pathlib import Path

import numpy as np

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))
from zodiac.runmeta import Run, load_config, parse_args  # noqa: E402


def strip(o, pat):
    if isinstance(o, dict):
        return {k: strip(v, pat) for k, v in o.items() if not pat.search(k)}
    if isinstance(o, list):
        return [strip(v, pat) for v in o]
    return o


def leaves(o, p=()):
    if isinstance(o, dict):
        for k, v in o.items():
            yield from leaves(v, p + (k,))
    elif isinstance(o, list) and len(o) <= 50:
        for i, v in enumerate(o):
            yield from leaves(v, p + (str(i),))
    elif not isinstance(o, list):
        yield p, o


def first_diff(a, b, p=()):
    if type(a) is not type(b):
        return "/".join(p) or "(root)"
    if isinstance(a, dict):
        for k in sorted(set(a) | set(b)):
            if k not in a or k not in b:
                return "/".join(p + (k,))
            d = first_diff(a[k], b[k], p + (k,))
            if d:
                return d
        return None
    if isinstance(a, list):
        if len(a) != len(b):
            return "/".join(p) + f" (length {len(a)} vs {len(b)})"
        for i, (x, y) in enumerate(zip(a, b)):
            d = first_diff(x, y, p + (str(i),))
            if d:
                return d
        return None
    if isinstance(a, float) and isinstance(b, float) and (a == b or (math.isnan(a) and math.isnan(b))):
        return None
    return None if a == b else "/".join(p)


def compare_stochastic(o, r):
    lo, lr = dict(leaves(o)), dict(leaves(r))
    common = set(lo) & set(lr)
    bools = sorted(k for k in common if isinstance(lo[k], bool) and isinstance(lr[k], bool))
    bool_diff = ["/".join(k) + f": {lo[k]} -> {lr[k]}" for k in bools if lo[k] != lr[k]]
    strs = sorted(k for k in common if isinstance(lo[k], str) and isinstance(lr[k], str) and k[-1] in
                  ("classification", "verdict", "verdict_context_aware", "selected"))
    str_diff = ["/".join(k) + f": {lo[k]} -> {lr[k]}" for k in strs if lo[k] != lr[k]]
    nums = [(k, lo[k], lr[k]) for k in common if isinstance(lo[k], (int, float)) and isinstance(lr[k], (int, float))
            and not isinstance(lo[k], bool)]
    absd = [abs(a - b) for _, a, b in nums if np.isfinite(a) and np.isfinite(b)]
    largest = sorted(((abs(a - b), "/".join(k), a, b) for k, a, b in nums if np.isfinite(a) and np.isfinite(b)),
                     reverse=True)[:5]
    return {"decision_fields_compared": len(bools) + len(strs), "decision_differences": bool_diff + str_diff,
            "numbers_compared": len(nums), "numbers_identical": sum(d == 0 for d in absd),
            "largest_differences": [{"path": p, "original": a, "replication": b} for _, p, a, b in largest],
            "structure_only_in_original": len(set(lo) - set(lr)), "structure_only_in_replication": len(set(lr) - set(lo))}


def ks_2samp(a, b):
    """Two-sample Kolmogorov-Smirnov statistic and asymptotic p-value (Numerical Recipes 14.3, with the
    Stephens small-sample correction). Adequate at the sample sizes here (10,000+ per side)."""
    a, b = np.sort(a), np.sort(b)
    allv = np.concatenate([a, b])
    d = float(np.max(np.abs(np.searchsorted(a, allv, side="right") / len(a) - np.searchsorted(b, allv, side="right") / len(b))))
    ne = len(a) * len(b) / (len(a) + len(b))
    lam = (math.sqrt(ne) + 0.12 + 0.11 / math.sqrt(ne)) * d
    if lam < 1e-3:
        return d, 1.0
    q = 2 * sum((-1) ** (j - 1) * math.exp(-2 * j * j * lam * lam) for j in range(1, 101))
    return d, float(min(1.0, max(0.0, q)))


def two_prop(k1, n1, k2, n2):
    p = (k1 + k2) / (n1 + n2)
    se = math.sqrt(p * (1 - p) * (1 / n1 + 1 / n2)) if 0 < p < 1 else 0.0
    if se == 0:
        return 1.0
    z = (k1 / n1 - k2 / n2) / se
    return float(math.erfc(abs(z) / math.sqrt(2)))


def main() -> None:
    args = parse_args()
    cfg = load_config(args.config)
    pat = re.compile(cfg["volatile_key_pattern"])
    rep_dir = ROOT / cfg["replication_dir"]
    with Run("phase8_compare", args, cfg) as run:
        R = run.result
        files, ks, props = {}, [], []
        for rf in sorted(rep_dir.rglob("*.json")):
            rel = str(rf.relative_to(rep_dir))
            if rel.startswith("transcriptions/"):  # rebuilt transcription files (no run metadata): must be identical
                of = ROOT / rel
                d = first_diff(strip(json.loads(of.read_text()), pat), strip(json.loads(rf.read_text()), pat))
                files[rel] = {"original": rel, "kind": "deterministic", "identical": d is None, "first_difference": d}
                continue
            orig_rel = cfg["analysis_pairs"].get(rel, rel)
            of = ROOT / "results" / orig_rel
            if not of.exists():
                files[rel] = {"status": "no original"}
                continue
            o, r = json.loads(of.read_text()), json.loads(rf.read_text())
            seed_o = o["meta"].get("seed")
            det = ((seed_o == 0 or rel in cfg["deterministic_extra"]) and rel not in cfg["analysis_pairs"]
                   and not any(re.fullmatch(x, rel) for x in cfg["stochastic_extra"]))
            e = {"original": f"results/{orig_rel}", "original_seed": seed_o, "replication_seed": r["meta"].get("seed"),
                 "original_status": o["meta"]["status"], "replication_status": r["meta"]["status"],
                 "replication_commit": r["meta"]["git"]["commit"], "replication_dirty": r["meta"]["git"]["dirty"],
                 "kind": "deterministic" if det else "stochastic"}
            so, sr = strip(o["result"], pat), strip(r["result"], pat)
            if det:
                d = first_diff(so, sr)
                e["identical"] = d is None
                e["first_difference"] = d
            else:
                e.update(compare_stochastic(so, sr))
            files[rel] = e
            # control score distributions
            if re.fullmatch(r"phase5/controls_Z\d+_C\d_\w+\.json", rel):
                for vid, vo in o["result"]["variants"].items():
                    vr = r["result"]["variants"].get(vid)
                    for c in vo["s"]:
                        a, b = np.array(vo["s"][c], float), np.array(vr["s"][c], float)
                        D, pv = ks_2samp(a, b)
                        ks.append({"file": rel, "variant": vid, "configuration": c, "n": [len(a), len(b)],
                                   "D": D, "p": pv,
                                   "median": [float(np.median(a)), float(np.median(b))]})
            if rel == "phase5/solver_gate_amendment1.json":
                for k, vo in o["result"]["gate_by_config"].items():
                    vr = r["result"]["gate_by_config"][k]
                    n1, n2 = vo["replicates"], vr["replicates"]
                    k1, k2 = round(vo["best_ge_truth_rate"] * n1), round(vr["best_ge_truth_rate"] * n2)
                    props.append({"file": rel, "item": k, "original": [k1, n1], "replication": [k2, n2],
                                  "p": two_prop(k1, n1, k2, n2)})
            if rel == "phase2/blind_windows.json":
                for cond, byL in o["result"]["conditions"].items():
                    for L, vo in byL.items():
                        vr = r["result"]["conditions"].get(cond, {}).get(L)
                        if L == "full_text" or not vr:
                            continue
                        a, b = vo["all_windows"], vr["all_windows"]
                        for key, cnt in (("best_ge_truth_rate", "best_ge_truth"), ("exact_rate", "exact")):
                            props.append({"file": rel, "item": f"{cond}|{L}|{key}", "original": [a[cnt], a["n"]],
                                          "replication": [b[cnt], b["n"]], "p": two_prop(a[cnt], a["n"], b[cnt], b["n"])})
        for fam, lst in (("ks", ks), ("proportions", props)):
            thr = cfg["alpha"] / max(1, len(lst))
            for t in lst:
                t["diverges"] = t["p"] < thr
            R[fam] = {"tests": len(lst), "threshold": thr, "divergent": [t for t in lst if t["diverges"]],
                      "min_p": min((t["p"] for t in lst), default=None), "all": lst}
        R["files"] = files
        det = [k for k, v in files.items() if v.get("kind") == "deterministic"]
        sto = [k for k, v in files.items() if v.get("kind") == "stochastic"]
        R["summary"] = {
            "files_compared": len(files),
            "deterministic": len(det),
            "deterministic_not_identical": [k for k in det if not files[k]["identical"]],
            "stochastic": len(sto),
            "stochastic_with_decision_differences": [k for k in sto if files[k]["decision_differences"]],
            "ks_divergent": len(R["ks"]["divergent"]), "proportion_divergent": len(R["proportions"]["divergent"]),
            "replication_runs_not_complete": [k for k, v in files.items() if v.get("replication_status") not in (None, "complete")],
            "dirty_replication_runs": [k for k, v in files.items() if v.get("replication_dirty")],
        }


if __name__ == "__main__":
    main()
