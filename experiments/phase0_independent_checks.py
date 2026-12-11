"""Phase 0: independent re-implementation of the prior AI package's structural claims.

Checks, each written from scratch here (not by importing the prior code):
  A. Z13 / Z32 equality pattern and descriptive statistics (vs provisional image reading and vs prior).
  B. Combinatorial counts (pattern arrangements, 26^u, P(26,u)).
  C. Window-profile comparison against Z408 / Z340 ciphertext windows (deterministic).
  D. Simulation ratios: uniform model checked against EXACT probabilities; empirical-iid model by an
     independent Monte Carlo with a different seed and larger N.
  E. Homophone controls: independent Monte Carlo of the prior's three encipherment models.
  F. Held-out known-key test: recomputed, and characterised.
Only Z408/Z340 keys and plaintexts are read from the prior script, as literal data via `ast`
(the prior code is never imported or executed here).
"""
from __future__ import annotations

import ast
import json
import math
import sys
from collections import Counter, defaultdict
from pathlib import Path

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))
from zodiac import stats as S  # noqa: E402
from zodiac.runmeta import ROOT, Run, load_config, parse_args  # noqa: E402


def extract_prior_keys(script: Path):
    """Pull the K['Z408'], K['Z340'] key strings and the P plaintext dict from the prior script as literals."""
    tree = ast.parse(script.read_text())
    K, P = {}, None
    for node in ast.walk(tree):
        if not isinstance(node, ast.Assign) or len(node.targets) != 1:
            continue
        t = node.targets[0]
        if isinstance(t, ast.Subscript) and isinstance(t.value, ast.Name) and t.value.id == "K":
            name = ast.literal_eval(t.slice if not isinstance(t.slice, ast.Index) else t.slice.value)
            strings = [n.value for n in ast.walk(node.value) if isinstance(n, ast.Constant) and isinstance(n.value, str)]
            keystr = max(strings, key=len)
            K[name] = dict(item.rsplit(":", 1) if name == "Z340" else item.split(":") for item in keystr.split())
        if isinstance(t, ast.Name) and t.id == "P" and isinstance(node.value, ast.Dict):
            P = ast.literal_eval(node.value)
    return K, P


def frac_to_float(f) -> float:
    return f.numerator / f.denominator


def z_vs_exact(k: int, n: int, p: float) -> float:
    return S.binom_two_sided_z(k, n, p)


def mc_profiles(rng, n_rep, n, m, probs, target_prof, tail_le, u):
    """Independent MC: bincount-based multiplicity profiles (different method from the prior's sort/lag)."""
    exact = tail = 0
    dsum = 0
    chunk = 50000
    tp = np.array(target_prof)
    done = 0
    while done < n_rep:
        b = min(chunk, n_rep - done)
        a = rng.choice(m, size=(b, n), p=probs)
        idx = a + m * np.arange(b)[:, None]
        counts = np.bincount(idx.ravel(), minlength=b * m).reshape(b, m)
        distinct = (counts > 0).sum(1)
        sc = -np.sort(-counts, axis=1)
        L = len(tp)
        match = np.all(sc[:, :L] == tp, axis=1) & (sc[:, L:].sum(1) == 0 if m > L else True)
        exact += int(match.sum())
        tail += int((distinct <= u).sum() if tail_le else (distinct >= u).sum())
        dsum += int(distinct.sum())
        done += b
    return exact, tail, dsum / n_rep


def main() -> None:
    args = parse_args()
    cfg = load_config(args.config)
    rng = np.random.default_rng(args.seed)
    C = json.loads((ROOT / cfg["rerun_ciphertexts"]).read_text())
    PR = json.loads((ROOT / cfg["prior_results"]).read_text())
    K, P = extract_prior_keys(ROOT / cfg["prior_dir"] / cfg["prior_script"])
    zf = cfg["z_flag"]
    discrepancies = []

    with Run("phase0_independent_checks", args, cfg) as run:
        R = run.result
        R["label"] = "OBSERVATION (independent re-check of UNVERIFIED prior AI claims)"
        R["inputs"] = {"ciphertext_lengths": {k: len(v) for k, v in C.items()},
                       "keys_extracted": {k: len(v) for k, v in K.items()},
                       "plaintexts_extracted": {k: len(v) for k, v in P.items()}}

        # Internal consistency of the prior's control data: key(ciphertext) == stated plaintext.
        R["control_key_consistency"] = {k: "".join(K[k][x] for x in C[k]) == P[k] for k in K}

        # ---------- A. equality pattern ----------
        A = {}
        for t in ["Z13", "Z32"]:
            d = S.describe(C[t])
            prov = cfg["provisional_image_equality_classes"][t]
            prior = PR["statistics"][t]
            A[t] = {
                "describe": d,
                "matches_provisional_image_reading": d["equality_classes_1based"] == prov,
                "matches_prior": {
                    "profile": d["profile"] == prior["profile"],
                    "pairs": d["equal_pairs"] == prior["pairs"],
                    "ic": math.isclose(d["ic"], prior["ic"]),
                    "entropy": math.isclose(d["entropy_bits"], prior["entropy"]),
                    "pattern": d["pattern"] == prior["pattern"],
                },
            }
            for k, ok in A[t]["matches_prior"].items():
                if not ok:
                    discrepancies.append(f"A:{t}:{k}")
            if not A[t]["matches_provisional_image_reading"]:
                discrepancies.append(f"A:{t}:image_equality_classes")
        A["Z13_variants"] = {}
        for label, s in cfg["prior_z13_variants"].items():
            d = S.describe(s)
            pv = PR["variants"][label]
            ok = d["profile"] == pv["profile"] and d["equal_pairs"] == pv["pairs"] and d["length"] == pv["length"]
            A["Z13_variants"][label] = {"describe": d, "matches_prior": ok}
            if not ok:
                discrepancies.append(f"A:variant:{label}")
        A["Z13_variants"]["reverse_matches_prior_definition"] = cfg["prior_z13_variants"]["reverse"] == C["Z13"][::-1]
        # Symbol-identity check across the two short ciphers in the prior transcription.
        A["shared_symbols_Z13_Z32"] = sorted(set(C["Z13"]) & set(C["Z32"]))
        R["A_equality_pattern"] = A

        # ---------- B. combinatorics ----------
        B = {}
        for t in ["Z13", "Z32"]:
            prof = S.profile(C[t]); u = len(prof)
            mine = {"pattern_arrangements": S.n_patterns_with_profile(prof),
                    "unrestricted_homophonic_plaintexts": 26 ** u,
                    "strict_plaintexts": math.perm(26, u) if u <= 26 else 0}
            mine["conditional_pattern_probability"] = 1 / mine["pattern_arrangements"]
            prior = PR["statistics"][t]
            B[t] = {"mine": {k: (str(v) if isinstance(v, int) and v > 2**53 else v) for k, v in mine.items()},
                    "agree": {k: (prior[k] == v if isinstance(v, int) else math.isclose(prior[k], v))
                              for k, v in mine.items()}}
            for k, ok in B[t]["agree"].items():
                if not ok:
                    discrepancies.append(f"B:{t}:{k}")
        R["B_combinatorics"] = B

        # ---------- C. window profiles ----------
        Cw = []
        prior_sims = {(r["target"], r["control"], r["model"]): r for r in PR["simulations"]}
        for t in ["Z13", "Z32"]:
            n = len(C[t]); u = len(set(C[t])); tp = S.profile(C[t])
            for ctl in ["Z408", "Z340"]:
                c = C[ctl]
                wins = [c[i:i + n] for i in range(len(c) - n + 1)]
                exact = sum(S.profile(w) == tp for w in wins)
                tail = sum((len(set(w)) <= u) if t == "Z13" else (len(set(w)) >= u) for w in wins)
                mean = sum(len(set(w)) for w in wins) / len(wins)
                pr = prior_sims[(t, ctl, "all_overlapping_ciphertext_windows")]
                agree = (exact == pr["exact_profile"] and tail == pr["distinct_tail"] and len(wins) == pr["N"]
                         and math.isclose(mean, pr["mean_distinct"]))
                Cw.append(dict(target=t, control=ctl, windows=len(wins), exact_profile=exact, distinct_tail=tail,
                               mean_distinct=mean, agrees_with_prior=agree,
                               note="Overlapping windows are not independent samples; counts are descriptive only."))
                if not agree:
                    discrepancies.append(f"C:{t}:{ctl}")
        R["C_window_profiles"] = Cw

        # ---------- D. simulations ----------
        D = []
        nrep = cfg["monte_carlo"]["n_replicates"]
        for t in ["Z13", "Z32"]:
            n = len(C[t]); u = len(set(C[t])); tp = S.profile(C[t]); tail_le = t == "Z13"
            for ctl in ["Z408", "Z340"]:
                cnt = Counter(C[ctl]); m = len(cnt)
                # uniform: exact
                p_exact = frac_to_float(S.p_profile_uniform(tp, m))
                dist = S.p_distinct_uniform(n, m)
                p_tail = frac_to_float(sum(v for k, v in dist.items() if (k <= u if tail_le else k >= u)))
                mean_d = frac_to_float(sum(k * v for k, v in dist.items()))
                pr = prior_sims[(t, ctl, "uniform")]
                zu_e = z_vs_exact(pr["exact_profile"], pr["N"], p_exact)
                zu_t = z_vs_exact(pr["distinct_tail"], pr["N"], p_tail)
                D.append(dict(target=t, control=ctl, model="uniform", alphabet=m,
                              exact_p_profile=p_exact, exact_p_tail=p_tail, exact_mean_distinct=mean_d,
                              prior_exact_profile=pr["exact_profile"], prior_distinct_tail=pr["distinct_tail"],
                              prior_N=pr["N"], prior_mean_distinct=pr["mean_distinct"],
                              prior_rate_profile=pr["exact_profile"] / pr["N"],
                              prior_rate_profile_wilson95=S.wilson_ci(pr["exact_profile"], pr["N"]),
                              z_prior_vs_exact_profile=zu_e, z_prior_vs_exact_tail=zu_t,
                              consistent=abs(zu_e) < zf and abs(zu_t) < zf))
                if not D[-1]["consistent"]:
                    discrepancies.append(f"D:{t}:{ctl}:uniform")
                # empirical iid: independent MC
                probs = np.array(list(cnt.values()), dtype=float); probs /= probs.sum()
                e, tl, md = mc_profiles(rng, nrep, n, m, probs, tp, tail_le, u)
                pr = prior_sims[(t, ctl, "empirical_symbol_iid")]
                ze = S.two_proportion_z(e, nrep, pr["exact_profile"], pr["N"])
                zt = S.two_proportion_z(tl, nrep, pr["distinct_tail"], pr["N"])
                D.append(dict(target=t, control=ctl, model="empirical_symbol_iid", alphabet=m, N=nrep,
                              exact_profile=e, distinct_tail=tl, mean_distinct=md,
                              rate_profile=e / nrep, rate_profile_wilson95=S.wilson_ci(e, nrep),
                              prior_exact_profile=pr["exact_profile"], prior_distinct_tail=pr["distinct_tail"],
                              prior_N=pr["N"], prior_mean_distinct=pr["mean_distinct"],
                              z_mine_vs_prior_profile=ze, z_mine_vs_prior_tail=zt,
                              consistent=abs(ze) < zf and abs(zt) < zf))
                if not D[-1]["consistent"]:
                    discrepancies.append(f"D:{t}:{ctl}:empirical_symbol_iid")
        R["D_simulations"] = D

        # ---------- E. homophone controls ----------
        E = []
        hrep = cfg["monte_carlo"]["homophone_replicates"]
        cutoff = cfg["monte_carlo"]["z408_plaintext_cutoff"]
        prior_h = {(r["target"], r["key"], r["model"]): r for r in PR["homophone_controls"]}
        for t in ["Z13", "Z32"]:
            n = len(C[t]); u = len(set(C[t])); tp = S.profile(C[t]); tail_le = t == "Z13"
            for key in ["Z408", "Z340"]:
                groups = defaultdict(list)
                for sym, letter in K[key].items():
                    groups[letter].append(sym)
                src = P["Z408"][:cutoff]
                wins = [src[i:i + n] for i in range(len(src) - n + 1) if all(x in groups for x in src[i:i + n])]
                for mode in ["mono", "random_homophones", "cycled_homophones"]:
                    exact = tail = 0; dsum = 0
                    widx = rng.integers(0, len(wins), size=hrep)
                    for j in range(hrep):
                        text = wins[widx[j]]
                        if mode == "mono":
                            enc = text
                        elif mode == "random_homophones":
                            enc = [groups[x][rng.integers(len(groups[x]))] for x in text]
                        else:
                            off = {x: int(rng.integers(len(groups[x]))) for x in set(text)}
                            enc = []
                            for x in text:
                                enc.append(groups[x][off[x] % len(groups[x])]); off[x] += 1
                        d = len(set(enc)); dsum += d
                        exact += S.profile(enc) == tp
                        tail += (d <= u) if tail_le else (d >= u)
                    pr = prior_h[(t, key, mode)]
                    ze = S.two_proportion_z(exact, hrep, pr["exact_profile"], pr["N"])
                    zt = S.two_proportion_z(tail, hrep, pr["distinct_tail"], pr["N"])
                    E.append(dict(target=t, key=key, model=mode, N=hrep, eligible_windows=len(wins),
                                  exact_profile=exact, distinct_tail=tail, mean_distinct=dsum / hrep,
                                  rate_profile_wilson95=S.wilson_ci(exact, hrep),
                                  prior_exact_profile=pr["exact_profile"], prior_distinct_tail=pr["distinct_tail"],
                                  prior_N=pr["N"], prior_eligible_windows=pr["eligible_plaintext_windows"],
                                  prior_mean_distinct=pr["mean_distinct"],
                                  z_mine_vs_prior_profile=ze, z_mine_vs_prior_tail=zt,
                                  consistent=(abs(ze) < zf and abs(zt) < zf and len(wins) == pr["eligible_plaintext_windows"])))
                    if not E[-1]["consistent"]:
                        discrepancies.append(f"E:{t}:{key}:{mode}")
                    if run.over_budget():
                        raise TimeoutError("budget exceeded in homophone controls")
        R["E_homophone_controls"] = E

        # ---------- F. held-out known-key ----------
        F = []
        prior_hold = {(r["length"], r["control"]): r for r in PR["heldout"]}
        for n in [13, 32]:
            for ctl in ["Z408", "Z340"]:
                c, p = C[ctl], P[ctl]
                full = hits = covered = 0; W = len(c) - n + 1
                unseen_symbol_windows = 0
                for i in range(W):
                    train = dict(zip(c[:i] + c[i + n:], p[:i] + p[i + n:]))
                    pred = [train.get(x) for x in c[i:i + n]]
                    covered += sum(x is not None for x in pred)
                    hits += sum(a == b for a, b in zip(pred, p[i:i + n]))
                    full += all(a == b for a, b in zip(pred, p[i:i + n]))
                    unseen_symbol_windows += any(x is None for x in pred)
                pr = prior_hold[(n, ctl)]
                agree = (full, hits, covered) == (pr["full"], pr["hits"], pr["covered"])
                F.append(dict(length=n, control=ctl, windows=W, full=full, hits=hits, covered=covered,
                              total=W * n, windows_with_unseen_symbol=unseen_symbol_windows,
                              agrees_with_prior=agree))
                if not agree:
                    discrepancies.append(f"F:{n}:{ctl}")
        R["F_heldout_known_key"] = F
        R["discrepancies"] = discrepancies
        R["n_discrepancies"] = len(discrepancies)


if __name__ == "__main__":
    main()
