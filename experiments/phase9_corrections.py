"""Second-review corrections: values the corrected Phase 9 reports cite (findings F-02, F-03, F-04, F-06, F-08, F-09,
F-11 in registers/review2_findings.csv). Recomputed from stored result files; no solver is run and no ledger row added."""
from __future__ import annotations

import csv
import json
import sys
from pathlib import Path

import numpy as np

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))
sys.path.insert(0, str(ROOT / "experiments"))
from zodiac import phase5 as P  # noqa: E402
from zodiac.runmeta import Run, load_config, parse_args  # noqa: E402
from amend4_power_intervals import clopper_pearson  # noqa: E402


def J(p):
    return json.loads((ROOT / p).read_text())


def rate(k, n, conf):
    lo, hi = clopper_pearson(int(k), int(n), conf)
    return {"successes": int(k), "n": int(n), "rate": k / n, "ci": [lo, hi]}


def main() -> None:
    args = parse_args()
    cfg = load_config(args.config)
    conf = cfg["confidence"]
    with Run("phase9_corrections", args, cfg) as run:
        a = J(cfg["analysis"])
        acfg, res = a["config"], a["result"]["ciphers"]
        old = J(cfg["phase5_analysis"])["result"]["ciphers"]
        alpha = P.load_prereg()["decision"]["alpha"]
        fams = acfg["control_families"]
        adm_t = J(cfg["admissibility_targets"])["result"]["targets"]
        adm_c = J(cfg["admissibility_controls"])["result"]["controls_C3"]
        out = {"confidence": conf, "alpha": alpha, "power": {}, "seed": {}, "admissibility": {}}
        for c in ["Z13", "Z32"]:
            B_now, B_old = res[c]["B"], old[c]["B"]
            ctl = {f: J(acfg["controls_results"][c][f])["result"]["variants"] for f in fams}
            best = {b: {"primary": None, "secondary": None} for b in ("B_at_phase5", "B_now")}
            changed, p1, p2 = [], [], []
            for vid, v in res[c]["variants"].items():
                configs = list(v["target_s"])
                x = {k: np.asarray(ctl["C3_english"][vid]["s"][k], float) for k in configs}
                raw, ok2 = {}, {}
                for g in fams:
                    ref = {k: np.asarray(ctl[g][vid]["s"][k], float) for k in configs}
                    Tn = P.tmax(ref, ref)
                    t2 = {k: np.array([adm_t[f"{vid}|{k}"]["best_s"]]) for k in configs}
                    q = P.empirical_p(float(P.tmax(t2, ref)[0]), Tn)
                    p1.append(v["families"][g]["p"])
                    p2.append(q)
                    ok2[g] = min(1.0, B_now * q) < alpha
                    if g != "C3_english":
                        raw[g] = P.loo_p(Tn, P.tmax(x, ref), exclude_self=False)
                changed.append(all(ok2.values()))
                for name, B in (("B_at_phase5", B_old), ("B_now", B_now)):
                    ok = {g: np.minimum(1.0, B * p) < alpha for g, p in raw.items()}
                    prim = np.all(np.stack(list(ok.values())), axis=0)
                    sec = ok[fams[0]] & ok["C2_profile"]
                    for key, arr in (("primary", prim), ("secondary", sec)):
                        r = {**rate(arr.sum(), len(arr), conf), "variant": vid, "B": B}
                        if best[name][key] is None or r["rate"] > best[name][key]["rate"]:
                            best[name][key] = r
            out["power"][c] = {**best, "families_primary": [g for g in fams if g != "C3_english"],
                               "families_secondary": [fams[0], "C2_profile"],
                               "note": "highest rate over variants; interval is exact (Clopper-Pearson) per replicate. "
                                       "C3 source positions are not stored, so replicates whose source windows overlap "
                                       "cannot be counted once; the interval is therefore somewhat too narrow."}
            out["seed"][c] = {"smallest_p_primary_solve": min(p1), "smallest_p_second_solve": min(p2),
                              "smallest_corrected_p_second_solve": min(1.0, B_now * min(p2)),
                              "decision_rule_met_with_second_solve": bool(all(changed)),
                              "decision_changed_by_second_solve": bool(all(changed)) != bool(res[c]["statistically_promising"])}
            keys = [k for k in adm_t if k.startswith(c)]
            kmin = min(keys, key=lambda k: (adm_t[k]["meaningful_near_best"], adm_t[k]["distinct_near_best"]))
            d = np.array(adm_c[kmin]["distinct_near_best"])
            out["admissibility"][c] = {"configuration_with_fewest": kmin,
                                       "target_distinct_near_best": adm_t[kmin]["distinct_near_best"],
                                       "target_meaningful_near_best": adm_t[kmin]["meaningful_near_best"],
                                       "c3_replicates": int(len(d)), "c3_fewest_distinct_near_best": int(d.min()),
                                       "c3_with_at_most_target_count": int((d <= adm_t[kmin]["distinct_near_best"]).sum()),
                                       "configurations": len(keys),
                                       "configurations_with_one_readable_reading": sum(
                                           adm_t[k]["meaningful_near_best"] <= 1 for k in keys)}
        # F-08 blind test: non-overlapping windows, exact intervals, repeat structure, solver
        bw = J(cfg["blind_windows"])["result"]
        blind = {}
        for cond, d in bw["conditions"].items():
            for L in ("13", "32"):
                no, al = d[L]["non_overlapping_windows"], d[L]["all_windows"]
                blind[f"{cond}|{L}"] = {"all_windows": al["n"], "non_overlapping": no["n"], "exact_non_overlapping": no["exact"],
                                        "exact_ci_non_overlapping": list(clopper_pearson(no["exact"], no["n"], conf)),
                                        "mean_distinct_symbols_all_windows": al["mean_distinct_symbols"],
                                        "confident_rate_all_windows": al["confident_rate"]}
        out["blind"] = {"conditions": blind, "solver_restarts_short_windows": bw["solver_settings"]["short"]["restarts"],
                        "phase5_amended_solver_restarts": P.load_prereg()["solver"]["restarts"] if "solver" in P.load_prereg() else None}
        # F-09 Phase 7 reasons
        au = J(cfg["audit"])["result"]
        cl = au["claims"]
        inv = {k: v for k, v in cl.items() if v["classification"] == "INVALID"}
        not_run = [k for k, v in inv.items() if not v["variants"] or v["k1_type"] == "not_mechanical"]
        length_only = [k for k, v in inv.items() if v["variants"] and all(x.get("status") == "length mismatch" for x in v["variants"].values())]
        conflict = [k for k, v in inv.items() if any(x.get("status") == "aligned" and x.get("homophonic_conflicts", 0) > 0 for x in v["variants"].values())]
        nonu = [k for k, v in cl.items() if v["classification"] == "VALID_BUT_NONUNIQUE"]
        rows = list(csv.DictReader(open(ROOT / "registers/trial_ledger.csv")))
        out["phase7"] = {"invalid": len(inv), "invalid_not_run_mechanically": len(not_run), "invalid_length_mismatch_only": len(length_only),
                         "invalid_repeat_pattern_conflict": len(conflict),
                         "invalid_other_unstated_step": len(inv) - len(set(not_run) | set(length_only) | set(conflict)),
                         "valid_nonunique_variants": [len(cl[k]["variants"]) for k in nonu],
                         "valid_nonunique_conflict_free_variants": [sum(x.get("status") == "aligned" and x.get("homophonic_conflicts") == 0
                                                                        for x in cl[k]["variants"].values()) for k in nonu],
                         "alternatives_search_configurations": len(au["K3_alternatives"]),
                         "alternatives_search_ledger_rows": sum(r["phase"] == "7" and "prior_claim_check" not in r["method"] for r in rows)}
        # F-06 Phase 8 scope
        cmp_ = J(cfg["compare"])["result"]
        names = json.dumps(cmp_)
        first = list(csv.DictReader(open(ROOT / "registers/review_findings.csv")))
        out["phase8_scope"] = {"replication_compared_C1m_controls": "C1m" in names,
                               "replication_compared_amendment3_analysis": "analysis_amendment3" in names,
                               "replication_compared_amendment4": "amendment4" in names,
                               "replication_compared_phase9": "phase9" in names,
                               "first_review_findings_applied": sum(r["action"].startswith("APPLIED") for r in first),
                               "first_review_findings_report_only": sum(not r["action"].startswith("APPLIED") for r in first)}
        # F-11 Amendment 4 interval convention
        pi = J(cfg["power_intervals"])["result"]["by_configuration"]
        out["amendment4"] = {k: {"clusters": v["clusters"], "one_sided_upper": 1 - (1 - conf) ** (1 / v["clusters"])
                                 if v["per_cluster"]["successes"] == 0 else None} for k, v in pi.items()}
        run.result.update(out)


if __name__ == "__main__":
    main()
