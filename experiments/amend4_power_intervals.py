"""Amendment 4, supplementary (dated note 2026-12-22, written after step 2 results were known): power proxy with
95% Clopper-Pearson intervals, per positive and per cluster of overlapping source windows. Re-analysis of existing
chunk files only; no solving, no Z32."""
from __future__ import annotations

import glob
import json
import sys
from pathlib import Path

import math

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))
from zodiac.runmeta import Run, load_config, parse_args  # noqa: E402


def _binom_cdf(k: int, n: int, p: float) -> float:
    if p <= 0:
        return 1.0
    if p >= 1:
        return 0.0 if k < n else 1.0
    lp, lq = math.log(p), math.log1p(-p)
    return min(1.0, sum(math.exp(math.lgamma(n + 1) - math.lgamma(i + 1) - math.lgamma(n - i + 1) + i * lp + (n - i) * lq)
                        for i in range(k + 1)))


def _solve(f, target: float) -> float:
    lo, hi = 0.0, 1.0                     # f decreasing in p
    for _ in range(200):
        mid = (lo + hi) / 2
        if f(mid) > target:
            lo = mid
        else:
            hi = mid
    return (lo + hi) / 2


def clopper_pearson(k: int, n: int, conf: float):
    """Exact two-sided interval by inverting the binomial CDF (no scipy in the pinned environment)."""
    a = 1 - conf
    hi = 1.0 if k == n else _solve(lambda p: _binom_cdf(k, n, p), a / 2)
    lo = 0.0 if k == 0 else _solve(lambda p: _binom_cdf(k - 1, n, p), 1 - a / 2)
    return lo, hi


def clusters(starts, L):
    """Connected components of windows [s, s+L) that share a character."""
    order = sorted(set(starts))
    comp, cid, end = {}, -1, None
    for s in order:
        if end is None or s >= end:
            cid += 1
            end = s + L
        else:
            end = max(end, s + L)
        comp[s] = cid
    return comp, cid + 1


def main() -> None:
    args = parse_args()
    cfg = load_config(args.config)
    with Run("amend4_power_intervals", args, cfg) as run:
        pg = json.loads((ROOT / cfg["power_gate"]).read_text())["result"]["by_configuration"]
        rows = {}
        for f in sorted(glob.glob(str(ROOT / cfg["chunks_glob"]))):
            r = json.loads(Path(f).read_text())["result"]
            rows.setdefault(r["configuration"], []).extend(r["rows"])
        out = {}
        for c, rs in rows.items():
            null_max = pg[c]["null_max"]
            starts = [int(x["source"].split("@")[1]) for x in rs]
            comp, ncl = clusters(starts, cfg["window_length"])
            hit = [x["s"] > null_max for x in rs]
            k, n = sum(hit), len(rs)
            cl_hit = {}
            for s, h in zip(starts, hit):
                cl_hit[comp[s]] = cl_hit.get(comp[s], False) or h
            kc = sum(cl_hit.values())
            sizes = {}
            for s in starts:
                sizes[comp[s]] = sizes.get(comp[s], 0) + 1
            lo, hi = clopper_pearson(k, n, cfg["confidence"])
            clo, chi = clopper_pearson(kc, ncl, cfg["confidence"])
            out[c] = {"positives": n, "distinct_windows": len(set(starts)), "clusters": ncl,
                      "largest_cluster": max(sizes.values()),
                      "per_positive": {"successes": k, "estimate": k / n, "ci95": [lo, hi]},
                      "per_cluster": {"successes": kc, "estimate": kc / ncl, "ci95": [clo, chi]},
                      "upper_bound_below_threshold": chi < cfg["threshold"],
                      "matches_power_gate_point_estimate": abs(k / n - pg[c]["power_proxy"]) < 1e-12}
            if not out[c]["matches_power_gate_point_estimate"]:
                raise RuntimeError(f"{c}: recomputed proxy differs from power_gate.json")
        run.result.update({"label": "OBSERVATION (supplementary, after results; dated note 2026-12-22)",
                           "confidence": cfg["confidence"], "window_length": cfg["window_length"],
                           "by_configuration": out})


if __name__ == "__main__":
    main()
