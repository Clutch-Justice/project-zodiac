"""Phase 7: audit of published Z13/Z32 claims under configs/phase7/protocol.yaml (rules fixed before collection).

Reads configs/phase7/claims.yaml (public) and private/phase7/claims_private.yaml (withheld Z32 plaintexts). Writes
results/phase7/audit.json with counts, scores and classifications only: no withheld plaintext and no solver output
is written to results/. Never prints a plaintext.
"""
from __future__ import annotations

import json
import sys
from collections import defaultdict
from pathlib import Path

import numpy as np
import yaml

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))
import hashlib  # noqa: E402

from zodiac import ledger  # noqa: E402
from zodiac import phase5 as P  # noqa: E402
from zodiac.controls import invert_key, parse_key_js  # noqa: E402
from zodiac.runmeta import Run, load_config, parse_args  # noqa: E402

LET = set("ABCDEFGHIJKLMNOPQRSTUVWXYZ")


def conflicts(units, seq):
    """Homophonic conflicts (a repeated glyph with different letters) and extra simple-substitution conflicts
    (one letter on different glyphs)."""
    by_g, by_l = defaultdict(set), defaultdict(set)
    for u, g in zip(units, seq):
        by_g[g].add(u)
        by_l[u].add(g)
    homo = sum(len(v) - 1 for v in by_g.values())
    mono_extra = sum(len(v) - 1 for v in by_l.values())
    return homo, homo + mono_extra


def classes(seq):
    first = {}
    return np.array([first.setdefault(g, len(first)) for g in seq])


def fits(s, cls, mono):
    m = {}
    for c, ch in zip(cls, s):
        if m.setdefault(c, ch) != ch:
            return False
    return (len(set(m.values())) == len(m)) if mono else True


def window_alternatives(running, cls, mono, cap):
    """Distinct windows of the held-out running text that fit the pattern (vectorised on equal-glyph pairs)."""
    x = np.frombuffer(running.encode(), dtype=np.uint8)
    N = len(cls)
    W = np.lib.stride_tricks.sliding_window_view(x, N)
    ok = np.ones(len(W), dtype=bool)
    for i in range(N):
        for j in range(i + 1, N):
            if cls[i] == cls[j]:
                ok &= W[:, i] == W[:, j]
            elif mono:
                ok &= W[:, i] != W[:, j]
    idx = np.nonzero(ok)[0]
    distinct = {bytes(W[k]).decode() for k in idx[:cap]}
    return {"windows_tested": int(len(W)), "fitting_windows": int(len(idx)), "distinct_fitting": len(distinct) if len(idx) <= cap else f">= {len(distinct)} (cap)"}


def name_alternatives(names, cls, mono):
    N = len(cls)
    uniq = sorted(set(n for n in names if n.isalpha()))
    single = [n for n in uniq if len(n) == N and fits(n, cls, mono)]
    by_len = defaultdict(list)
    for n in uniq:
        by_len[len(n)].append(n)
    pairs = 0
    for L1, a in by_len.items():
        b = by_len.get(N - L1, [])
        for s1 in a:
            for s2 in b:
                if fits(s1 + s2, cls, mono):
                    pairs += 1
    return {"distinct_names": len(uniq), "single_names_fitting": len(single), "two_name_sequences_fitting": pairs}


def main() -> None:
    args = parse_args()
    cfg = load_config(args.config)
    pr = P.load_prereg()
    claims = yaml.safe_load((ROOT / cfg["claims"]).read_text())["claims"]
    priv = yaml.safe_load((ROOT / cfg["private_claims"]).read_text())
    with Run("phase7_audit", args, cfg) as run:
        R = run.result
        P.verify_model(pr)
        lm = P.get_lm(str(ROOT / pr["scoring"]["model_file"]))
        ctx = P.control_context(pr)
        src = P.heldout_sources(ctx["zip"])
        variants = {c: P.load_variants(pr, c) for c in ["Z13", "Z32"]}
        glyphs = json.loads((ROOT / "transcriptions" / "symbols.json").read_text())["glyphs"]
        analysis = json.loads((ROOT / cfg["phase5_analysis"]).read_text())["result"]["ciphers"]
        adm = json.loads((ROOT / cfg["phase5_admissibility"]).read_text())["result"]["targets"]
        ctl = {}
        for c in ["Z13", "Z32"]:
            for fam in ["C1_uniform", "C3_english"]:
                ctl[(c, fam)] = json.loads((ROOT / f"results/phase5/controls_{c}_{fam}.json").read_text())["result"]["variants"]

        # K3 per (variant, family): claim-independent
        k3 = {}
        for c, vs in variants.items():
            for vid, seq in vs.items():
                cls = classes(seq)
                for fam, mono in [("homophonic", False), ("monoalphabetic", True)]:
                    k3[f"{vid}|{fam}"] = {"running_text": window_alternatives(src["running"], cls, mono, cfg["distinct_cap"]),
                                          "names": name_alternatives(src["names"], cls, mono)}
                k3[f"{vid}|homophonic"]["phase5_admissibility_distinct_near_best"] = adm[f"{vid}|homophonic"]["distinct_near_best"]
        R["K3_alternatives"] = k3

        out = {}
        for cl in claims:
            cid, c = cl["id"], cl["cipher"]
            k1t = cl["k1"]["type"]
            rec = {"cipher": c, "k1_type": k1t, "K2_discretionary_steps": len(cl.get("discretionary_steps") or []),
                   "K2_undisclosed_steps": len(cl.get("undisclosed_steps") or []), "variants": {}}
            units = None
            if k1t == "substitution":
                units = cl["k1"]["units"]
            elif k1t == "substitution_private":
                p = priv[cid]
                units = p.get("units") or "".join(ch for ch in p["plaintext"].upper() if ch.isalnum())
            if units is not None:
                rec["units"] = len(units)
                for vid, seq in variants[c].items():
                    if len(units) != len(seq):
                        rec["variants"][vid] = {"status": "length mismatch", "units": len(units), "glyphs": len(seq)}
                        continue
                    h, m = conflicts(units, seq)
                    v = {"status": "aligned", "homophonic_conflicts": h, "simple_substitution_conflicts": m}
                    if set(units) <= LET:
                        s = lm.per_char(units)
                        v["lm_score_per_letter"] = round(s, 4)
                        for fam in ["C1_uniform", "C3_english"]:
                            null = np.array(ctl[(c, fam)][vid]["s"]["homophonic"])
                            v[f"percentile_vs_{fam}_best"] = float(np.mean(null <= s))
                        tb = analysis[c]["variants"][vid]["target_s"]["homophonic"]
                        v["solver_best_on_cipher"] = tb
                        v["solver_found_higher_scoring_alternative"] = bool(tb > s)
                    else:
                        v["lm_score_per_letter"] = "n/a (non-letter units)"
                    rec["variants"][vid] = v
            elif k1t == "procedure_pc001":
                # Reproduce the stated intermediate digits from the Z340 key, as far as the sources allow.
                key = {s: v[0] for s, v in invert_key(parse_key_js(ROOT / cfg["key_js"])["letters340"]).items()}
                seq = variants[c]["Z13.canonical"]
                stated = cl["stated_intermediates"]["digits"]
                keyed, match_plain, match_mod10 = 0, 0, 0
                for g, d in zip(seq, stated):
                    a = glyphs[g].get("ascii")
                    if a in key:
                        keyed += 1
                        n = ord(key[a]) - 64
                        match_plain += str(n) == d
                        match_mod10 += str(n % 10) == d
                diffs = "".join(str(abs(int(a) - int(b))) for a, b in zip(stated, stated[1:]))
                tri = cl["stated_intermediates"]["differences"]
                rec["variants"]["Z13.canonical"] = {
                    "status": "procedure", "keyed_glyphs": keyed,
                    "stated_digits_matching_letter_number": match_plain,
                    "stated_digits_matching_last_digit_of_letter_number": match_mod10,
                    "unkeyed_glyph_digits_taken_from_claim": len(stated) - keyed,
                    "differences_reproduce_stated": diffs == tri,
                    "trifid_triples_outside_1to3": sum(any(ch not in "123" for ch in tri[i:i + 3]) for i in range(0, len(tri), 3))}
            else:
                rec["k1_reason"] = cl["k1"].get("reason", "")

            # classification, rules from configs/phase7/protocol.yaml, first match wins
            vs = [v for v in rec["variants"].values() if v.get("status") == "aligned"]
            reproduced_any = any(v["homophonic_conflicts"] == 0 for v in vs)
            if rec["K2_undisclosed_steps"] > 0:
                cls_, why = "INVALID", "needs a step the sources do not state"
            elif k1t == "not_mechanical":
                cls_, why = "INVALID", "method cannot be run mechanically from the sources"
            elif k1t in ("substitution", "substitution_private") and not reproduced_any:
                cls_, why = "INVALID", "conflicts with the cipher's repeat pattern, or wrong length, on every frozen variant"
            elif (len(vs) == len(variants[c]) and all(v["homophonic_conflicts"] == 0 for v in vs)
                  and rec["K2_discretionary_steps"] == 0
                  and all(k3[f"{vid}|homophonic"]["running_text"]["fitting_windows"] == 0
                          and k3[f"{vid}|homophonic"]["names"]["single_names_fitting"] + k3[f"{vid}|homophonic"]["names"]["two_name_sequences_fitting"] <= 1
                          for vid in variants[c])
                  and analysis[c]["statistically_promising"]
                  and bool(cl.get("independent_documentary_support"))):
                cls_, why = "POTENTIALLY_CORROBORATED", "all protocol conditions met"
            else:
                ok = [vid for vid, v in rec["variants"].items() if v.get("homophonic_conflicts") == 0]
                cls_, why = "VALID_BUT_NONUNIQUE", f"reproduces without conflicts on {', '.join(ok)}; not singled out (K3, K4)"
            rec["classification"], rec["reason"] = cls_, why
            rec["reproduced"] = ("yes (" + ", ".join(vid for vid, v in rec["variants"].items() if v.get("homophonic_conflicts") == 0) + ")") if reproduced_any else (
                "partly (stated intermediates checked; final step unspecified)" if k1t == "procedure_pc001" else "no")
            out[cid] = rec
        R["claims"] = out
        rows = [{"trial_id": f"P7-{cid}", "timestamp": run.meta["start_utc"], "phase": "7", "cipher": r["cipher"],
                 "method": f"prior_claim_check_{cid}",
                 "parameters_hash": hashlib.sha256(json.dumps({"claim": cid, "k1": r["k1_type"]}).encode()).hexdigest()[:16],
                 "transcription_variant": "all frozen variants", "corpus": f"brown_order5:{pr['scoring']['model_sha256'][:12]}",
                 "seed": str(args.seed), "git_commit": run.meta["git"]["commit"], "result_file": "phase7/audit.json",
                 "status": "complete"} for cid, r in out.items()]
        ledger.append(rows)
        R["ledger_rows_appended"] = [r["trial_id"] for r in rows]
        R["counts"] = {k: sum(1 for v in out.values() if v["classification"] == k) for k in ["INVALID", "VALID_BUT_NONUNIQUE", "POTENTIALLY_CORROBORATED"]}


if __name__ == "__main__":
    main()
