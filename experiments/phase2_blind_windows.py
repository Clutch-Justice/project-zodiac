"""Phase 2: blind recovery test on short windows of Z408 and Z340."""
from __future__ import annotations

import json
import sys
from pathlib import Path

import numpy as np
from joblib import Parallel, delayed

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))
from zodiac.blind import solve_window  # noqa: E402
from zodiac.controls import read_grid  # noqa: E402
from zodiac.runmeta import ROOT, Run, load_config, parse_args  # noqa: E402
from zodiac.stats import wilson_ci  # noqa: E402


def summarise(rows, median_ref):
    n = len(rows)
    if n == 0:
        return {"n": 0}
    acc = np.array([r["char_accuracy"] for r in rows])
    conf = [r["best_score_per_char"] >= median_ref and r["convergence"] >= 0.5 for r in rows]
    wrong = acc < 0.5
    cw = int(sum(c and w for c, w in zip(conf, wrong)))
    cc = int(sum(conf))
    exact = int(sum(r["exact"] for r in rows))
    ge = int(sum(r["best_ge_truth"] for r in rows))
    return {
        "n": n, "mean_char_accuracy": float(acc.mean()), "median_char_accuracy": float(np.median(acc)),
        "accuracy_quantiles": {str(q): float(np.percentile(acc, q)) for q in [10, 25, 50, 75, 90]},
        "share_acc_ge_0.5": float((acc >= 0.5).mean()), "share_acc_ge_0.8": float((acc >= 0.8).mean()),
        "exact": exact, "exact_rate": exact / n, "exact_ci95": wilson_ci(exact, n),
        "best_ge_truth": ge, "best_ge_truth_rate": ge / n,
        "truth_rank1": int(sum(r["truth_rank"] == 1 for r in rows)),
        "truth_rank_median": float(np.median([r["truth_rank"] for r in rows])),
        "confident": cc, "confident_rate": cc / n,
        "confident_wrong": cw, "confident_wrong_rate": cw / n, "confident_wrong_ci95": wilson_ci(cw, n),
        "wrong_given_confident": (cw / cc) if cc else None,
        "mean_distinct_symbols": float(np.mean([r["distinct_symbols"] for r in rows])),
        "mean_distinct_restart_outputs": float(np.mean([r["distinct_restart_outputs"] for r in rows])),
    }


def main() -> None:
    args = parse_args()
    cfg = load_config(args.config)
    rng = np.random.default_rng(args.seed)
    with Run("phase2_blind_windows", args, cfg) as run:
        R = run.result
        R["label"] = "OBSERVATION (blind solver output scored against hidden published plaintext)"
        cres = json.loads((ROOT / cfg["corpus_result"]).read_text())["result"]
        cal = json.loads((ROOT / cfg["calibration_result"]).read_text())
        rep = json.loads((ROOT / cfg["reproduce_result"]).read_text())["result"]
        lm_path = str(ROOT / cres["model_file"])
        short, long_ = cal["config"]["classes"]["short"], cal["config"]["classes"]["long"]
        tau_s = cal["result"]["by_class"]["short"]["chosen_tau_start"]
        tau_l = cal["result"]["by_class"]["long"]["chosen_tau_start"]
        tau_end = cal["config"]["tau_end"]
        R["solver_settings"] = {"short": {"restarts": short["restarts"], "sweeps": short["sweeps"], "tau_start": tau_s, "tau_end": tau_end},
                                "long": {"restarts": long_["restarts"], "sweeps": long_["sweeps"], "tau_start": tau_l, "tau_end": tau_end},
                                "calibration_git_commit": cal["meta"]["git"]["commit"]}
        kv = ROOT / cfg["keyviz_dir"]
        n408 = cfg["z408"]["solved_length"]
        ct408, pt408 = read_grid(kv / cfg["z408"]["ct"])[:n408], read_grid(kv / cfg["z408"]["pt"])[:n408]
        ct340, pt340 = read_grid(kv / cfg["z340"]["ct"]), read_grid(kv / cfg["z340"]["pt"])
        perm = rep["Z340"]["reading_order_permutation_0based"]
        data = {"Z408_as_written": (ct408, pt408),
                "Z340_reading_order": ("".join(ct340[i] for i in perm), "".join(pt340[i] for i in perm)),
                "Z340_as_written": (ct340, pt340)}
        flags = {p - 1 for p in cfg["z408_flag_positions"]}
        jobs, meta = [], []
        for cond in cfg["conditions"]:
            ct, pt = data[cond]
            for L in cfg["window_lengths"]:
                for s in range(len(ct) - L + 1):
                    seed = int(rng.integers(0, 2**31))
                    jobs.append(delayed(solve_window)(list(ct[s:s + L]), pt[s:s + L], lm_path, seed,
                                                      short["restarts"], short["sweeps"], tau_s, tau_end))
                    meta.append({"cond": cond, "L": L, "start": s,
                                 "flagged": cond == "Z408_as_written" and any(s <= f < s + L for f in flags)})
            if cfg["full_length"]:
                seed = int(rng.integers(0, 2**31))
                jobs.append(delayed(solve_window)(list(ct), pt, lm_path, seed, long_["restarts"], long_["sweeps"], tau_l, tau_end))
                meta.append({"cond": cond, "L": len(ct), "start": 0, "flagged": False, "full": True})
        out = Parallel(n_jobs=cfg["n_jobs"])(jobs)
        med = {int(L): v["percentiles"]["50"] for L, v in cres["heldout_window_per_char_log10"].items()}
        R["confident_threshold_per_char"] = {str(k): v for k, v in med.items()}
        R["conditions"] = {}
        for cond in cfg["conditions"]:
            C = R["conditions"][cond] = {}
            for L in cfg["window_lengths"]:
                rows = [(o, m) for o, m in zip(out, meta) if m["cond"] == cond and m["L"] == L and not m.get("full")]
                C[str(L)] = {
                    "all_windows": summarise([o for o, _ in rows], med[L]),
                    "non_overlapping_windows": summarise([o for o, m in rows if m["start"] % L == 0], med[L]),
                }
                if cond == "Z408_as_written":
                    C[str(L)]["unflagged_windows"] = summarise([o for o, m in rows if not m["flagged"]], med[L])
                C[str(L)]["samples_non_overlapping"] = [
                    {"start_1based": m["start"] + 1, "truth": o["truth"], "best": o["best_plaintext"],
                     "acc": o["char_accuracy"], "best_per_char": o["best_score_per_char"], "truth_per_char": o["truth_score_per_char"],
                     "convergence": o["convergence"]}
                    for o, m in rows if m["start"] % L == 0][:10]
                C[str(L)]["most_confident_wrong"] = sorted(
                    [{"start_1based": m["start"] + 1, "truth": o["truth"], "best": o["best_plaintext"], "acc": o["char_accuracy"],
                      "best_per_char": o["best_score_per_char"], "convergence": o["convergence"]}
                     for o, m in rows if o["char_accuracy"] < 0.5], key=lambda d: -d["best_per_char"])[:5]
            full = [o for o, m in zip(out, meta) if m["cond"] == cond and m.get("full")]
            if full:
                f = full[0]
                C["full_text"] = {k: f[k] for k in ["length", "distinct_symbols", "char_accuracy", "exact", "best_ge_truth",
                                                    "best_score_per_char", "truth_score_per_char", "convergence"]}
                C["full_text"]["best_plaintext_head"] = f["best_plaintext"][:120]


if __name__ == "__main__":
    main()
