"""Second adversarial review (configs/phase9/review2_protocol.yaml): the main session's recomputations behind the
reviewer's numeric findings F-01, F-02, F-03 and F-08. Reads stored result files only; runs no solver and adds no
ledger row."""
from __future__ import annotations

import csv
import json
import sys
from pathlib import Path

import numpy as np

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))
from zodiac import phase5 as P  # noqa: E402
from zodiac.runmeta import Run, load_config, parse_args  # noqa: E402


def J(p):
    return json.loads((ROOT / p).read_text())


def cp_upper(k, n, conf=0.95):
    """Two-sided Clopper-Pearson upper bound for k = 0 (closed form)."""
    assert k == 0
    return 1 - ((1 - conf) / 2) ** (1 / n)


def main() -> None:
    args = parse_args()
    cfg = load_config(args.config)
    with Run("phase9_review2_checks", args, cfg) as run:
        a = J(cfg["analysis"])
        acfg, res = a["config"], a["result"]["ciphers"]
        old = J(cfg["phase5_analysis"])["result"]["ciphers"]
        alpha = P.load_prereg()["decision"]["alpha"]
        fams = acfg["control_families"]
        adm = J(cfg["admissibility_targets"])["result"]["targets"]
        out = {"alpha": alpha, "F01_attainability": {}, "F02_power": {}, "F03_seed": {}}
        for c in ["Z13", "Z32"]:
            B_now, B_old = res[c]["B"], old[c]["B"]
            ctl = {f: J(acfg["controls_results"][c][f])["result"]["variants"] for f in fams}
            n = len(next(iter(next(iter(ctl[fams[0]].values()))["s"].values())))
            out["F01_attainability"][c] = {"B_now": B_now, "replicates": n, "min_corrected_p": B_now / (n + 1),
                                           "attainable": B_now / (n + 1) < alpha,
                                           "replicates_needed": int(np.ceil(B_now / alpha))}
            pw, seed = {}, {}
            for vid, v in res[c]["variants"].items():
                configs = list(v["target_s"])
                x = {k: np.asarray(ctl["C3_english"][vid]["s"][k], float) for k in configs}
                raw = {}
                for g in fams:
                    if g == "C3_english":
                        continue
                    refg = {k: np.asarray(ctl[g][vid]["s"][k], float) for k in configs}
                    raw[g] = P.loo_p(P.tmax(refg, refg), P.tmax(x, refg), exclude_self=False)
                row = {}
                for name, B in (("B_at_phase5", B_old), ("B_now", B_now)):
                    ok = {g: np.minimum(1.0, B * p) < alpha for g, p in raw.items()}
                    prim = np.all(np.stack(list(ok.values())), axis=0)
                    sec = ok[fams[0]] & ok["C2_profile"]
                    row[name] = {"primary_pass": int(prim.sum()), "secondary_pass": int(sec.sum()), "n": int(len(prim)),
                                 "primary_ci95_upper": cp_upper(0, len(prim)) if prim.sum() == 0 else None,
                                 "secondary_ci95_upper": cp_upper(0, len(sec)) if sec.sum() == 0 else None}
                pw[vid] = row
                # F-03: p with the primary solve's score and with the second identical-settings solve (admissibility)
                sv = {}
                for f in fams:
                    ref = {k: np.asarray(ctl[f][vid]["s"][k], float) for k in configs}
                    Tn = P.tmax(ref, ref)
                    t1 = {k: np.array([v["target_s"][k]]) for k in configs}
                    t2 = {k: np.array([max(v["target_s"][k], adm[f"{vid}|{k}"]["best_s"])]) for k in configs}
                    t3 = {k: np.array([adm[f"{vid}|{k}"]["best_s"]]) for k in configs}
                    sv[f] = {"p_primary": P.empirical_p(float(P.tmax(t1, ref)[0]), Tn),
                             "p_second_solve": P.empirical_p(float(P.tmax(t3, ref)[0]), Tn),
                             "p_best_of_both": P.empirical_p(float(P.tmax(t2, ref)[0]), Tn),
                             "stored_p": v["families"][f]["p"]}
                seed[vid] = sv
            out["F02_power"][c] = pw
            allp = [(s[k], vid, f) for vid, sv in seed.items() for f, s in sv.items() for k in ("p_primary",)]
            all2 = [(s["p_second_solve"], vid, f) for vid, sv in seed.items() for f, s in sv.items()]
            out["F03_seed"][c] = {"by_variant": seed, "smallest_p_primary": min(allp)[0], "smallest_p_second_solve": min(all2)[0],
                                  "smallest_corrected_second_solve": min(1.0, B_now * min(all2)[0]),
                                  "max_abs_diff_stored_vs_recomputed": max(abs(s["p_primary"] - s["stored_p"]) for sv in seed.values() for s in sv.values())}
        # F-08: blind-test window counts and distinct symbols per 13-symbol Z408 window
        bw = J(cfg["blind_windows"])["result"]["conditions"]
        f08 = {}
        for cond, d in bw.items():
            for L in ("13", "32"):
                no = d[L]["non_overlapping_windows"]
                f08[f"{cond}|{L}"] = {"all_windows": d[L]["all_windows"]["n"], "non_overlapping": no["n"],
                                      "exact_rate_all": d[L]["all_windows"]["exact_rate"],
                                      "exact_rate_non_overlapping": no.get("exact_rate"),
                                      "ci95_upper_if_zero_of_non_overlapping": cp_upper(0, no["n"])}
        out["F08_blind"] = {"conditions": f08, "solver_settings_short": J(cfg["blind_windows"])["result"]["solver_settings"]["short"]}
        rows = list(csv.DictReader(open(ROOT / "registers/trial_ledger.csv")))
        out["F09_ledger_phase7_methods"] = sorted({r["method"].rsplit("_PC-", 1)[0] for r in rows if r["phase"] == "7"})
        run.result.update(out)


if __name__ == "__main__":
    main()
