"""Phase 5 analysis: the preregistered decision rule (PREREGISTRATION.md sections 6-7, 9).

Reads control results, target scores (public part only) and the ledger. Never reads private/.
"""
from __future__ import annotations

import json
import sys
from pathlib import Path

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))
from zodiac import ledger  # noqa: E402
from zodiac import phase5 as P  # noqa: E402
from zodiac.runmeta import ROOT, Run, load_config, parse_args  # noqa: E402


def main() -> None:
    args = parse_args()
    cfg = load_config(args.config)
    pr = P.load_prereg()
    alpha = pr["decision"]["alpha"]
    with Run("phase5_analysis", args, cfg) as run:
        run.result["amendments_applied"] = pr["amendments_applied"]
        # Amendment 3: an analysis config may name its control families (default: the preregistered four)
        FAMS = cfg.get("control_families", P.CONTROL_FAMILIES)
        if FAMS != P.CONTROL_FAMILIES:
            run.result["amendment3"] = {"file": P.AMENDMENT3[0], "sha256": P.AMENDMENT3[1],
                                        "control_families": P.load_amendment3()["analysis"]["control_families"]}
            if FAMS != run.result["amendment3"]["control_families"]:
                raise ValueError("control_families must equal amendment 3's list")
        tg = json.loads((ROOT / cfg["targets_result"]).read_text())
        targets = tg["result"]["targets"]
        rows = ledger.read_rows()
        ledger.validate(rows)
        if cfg.get("ledger_phases"):  # Phase 8 replication: use the denominator as it stood at Phase 5
            rows = [r for r in rows if r["phase"] in cfg["ledger_phases"]]
            run.result["ledger_phases"] = cfg["ledger_phases"]
        out = {}
        for cipher in ["Z13", "Z32"]:
            counted = [r for r in rows if r["cipher"] == cipher and r["counts_toward_denominator"] == "1"]
            other = [r for r in counted if not r["method"].startswith("prereg_primary_")]
            B = 1 + len(other)
            B_all = len(counted)
            configs = pr["configurations"][cipher]
            ctl = {}
            for fam in FAMS:
                d = json.loads((ROOT / cfg["controls_results"][cipher][fam]).read_text())
                ctl[fam] = {"meta": d["meta"], "variants": d["result"]["variants"], "budget": d["result"]["budget"]}
            res_c = {"B": B, "B_sensitivity_all_counted_rows": B_all, "variants": {}, "control_runs": {}}
            for fam in FAMS:
                res_c["control_runs"][fam] = {"file": cfg["controls_results"][cipher][fam], "status": ctl[fam]["meta"]["status"],
                                              "git": ctl[fam]["meta"]["git"], "budget": ctl[fam]["budget"]}
            all_pass = True
            compat_all = True
            for vid in pr["targets"][cipher]["variants"]:
                tgt_s = {c: np.array([targets[f"{vid}|{c}"]["s"]]) for c in configs}
                tgt_cov = {c: targets[f"{vid}|{c}"]["cov"] for c in configs}
                null_s = {f: {c: np.asarray(ctl[f]["variants"][vid]["s"][c], float) for c in configs} for f in FAMS}
                null_cov = {f: {c: np.asarray(ctl[f]["variants"][vid]["cov"][c], float) for c in configs} for f in FAMS}
                v = {"target_s": {c: float(tgt_s[c][0]) for c in configs}, "target_cov": tgt_cov, "families": {}}
                passes = []
                for f in FAMS:
                    ref = null_s[f]
                    T_null = P.tmax(ref, ref)
                    T_t = float(P.tmax(tgt_s, ref)[0])
                    p = P.empirical_p(T_t, T_null)
                    pc = min(1.0, B * p)
                    z = {c: float(P.standardise(tgt_s[c], ref[c])[0]) for c in configs}
                    # false-positive rate (leave-one-out, per variant): replicate x of family f is "promising"
                    # if its corrected p is < alpha against every family g (g == f excluding x itself).
                    n = len(T_null)
                    ok = np.ones(n, dtype=bool)
                    for g in FAMS:
                        refg = null_s[g]
                        Tg_null = P.tmax(refg, refg)
                        Tx = P.tmax(ref, refg)
                        pg = P.loo_p(Tg_null, Tx, exclude_self=(g == f))
                        ok &= np.minimum(1.0, B * pg) < alpha
                    meaningful = {c: float(np.mean(null_cov[f][c] >= cfg["meaningful_cov_threshold"])) for c in configs}
                    v["families"][f] = {
                        "replicates": n, "T_target": T_t, "p": p, "p_corrected": pc, "pass": pc < alpha,
                        "p_bonferroni_all_rows": min(1.0, B_all * p),
                        "z_target_by_config": z, "null_s_mean": {c: float(ref[c].mean()) for c in configs},
                        "null_s_sd": {c: float(ref[c].std(ddof=1)) for c in configs},
                        "null_T_quantiles_50_99_999": np.quantile(T_null, [0.5, 0.99, 0.999]).tolist(),
                        "false_positive_rate_loo": float(ok.mean()),
                        "share_meaningful_looking_cov_ge_0.80": meaningful,
                        "target_percentile": float(np.mean(T_null < T_t)),
                    }
                    passes.append(pc < alpha)
                v["all_families_pass"] = bool(all(passes))
                v["compatibility_pass_C1_C2"] = bool(v["families"][FAMS[0]]["pass"] and v["families"]["C2_profile"]["pass"])
                v["share_C3_ge_target"] = 1.0 - v["families"]["C3_english"]["target_percentile"]
                all_pass &= v["all_families_pass"]
                compat_all &= v["compatibility_pass_C1_C2"]
                res_c["variants"][vid] = v
            res_c["discretionary_exceptions"] = cfg["discretionary_exceptions"]
            res_c["statistically_promising"] = bool(all_pass and not cfg["discretionary_exceptions"])
            res_c["compatible_with_enciphered_language_all_variants"] = bool(compat_all)
            out[cipher] = res_c
        run.result["ciphers"] = out


if __name__ == "__main__":
    main()
