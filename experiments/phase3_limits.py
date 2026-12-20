"""Phase 3: unicity distance and expected number of meaningful decryptions per method family.

Applies src/zodiac/infotheory.py to the frozen Z13/Z32 variants, validates the estimate on the
Z408/Z340 control windows of Phase 2, and evaluates larger plaintext alphabets for Z32.
"""
from __future__ import annotations

import json
import math
import sys
from pathlib import Path

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))
from zodiac import infotheory as I  # noqa: E402
from zodiac.controls import read_grid  # noqa: E402
from zodiac.lm import NgramLM, brown_letters  # noqa: E402
from zodiac.runmeta import ROOT, Run, load_config, parse_args  # noqa: E402

L26 = math.log2(26)


def verdict(e_low_h: float, e_model: float) -> str:
    if e_low_h > 0:
        return "not unique (robust)"
    if e_model < 0:
        return "unique expected (robust)"
    return "depends on entropy"


def family_label(f):
    return f["family"] + (f"(k={f['param']})" if f["family"] == "homophonic_k" else
                          f"(p={f['param']})" if f["family"] == "periodic_poly" else "")


def main() -> None:
    args = parse_args()
    cfg = load_config(args.config)
    rng = np.random.default_rng(args.seed)
    with Run("phase3_limits", args, cfg) as run:
        R = run.result
        R["label"] = "OBSERVATION (arithmetic and measured entropies); verdicts are CONCLUSIONS under the stated assumptions"
        cres = json.loads((ROOT / cfg["corpus_result"]).read_text())["result"]
        freqs = [cres["train_letter_freq"][chr(65 + i)] for i in range(26)]
        ent = cfg["entropy"]

        # measured fragment cross-entropy (bits/letter) on held-out Brown
        lm = NgramLM.load(ROOT / cres["model_file"])
        texts = brown_letters(ROOT / cfg["corpus_file"])
        held = [v for k, v in sorted(texts.items()) if k.endswith("0")]
        lens = np.array([len(t) for t in held], dtype=float)
        frag = {}
        for N in ent["model_fragment_lengths"]:
            sc = []
            for _ in range(ent["fragment_windows"]):
                t = held[rng.choice(len(held), p=lens / lens.sum())]
                s = rng.integers(0, len(t) - N + 1)
                sc.append(-lm.score_str(t[s:s + N]) / N * math.log2(10))
            frag[N] = float(np.mean(sc))
        train_text = "".join(v for k, v in sorted(texts.items()) if not k.endswith("0"))
        cond = I.plugin_conditional_entropies(train_text, cfg["context_bound_max_order"])
        ctx_lb = {N: I.fragment_entropy_lower_bound(cond, min(ent["literature"].values()), N)
                  for N in ent["model_fragment_lengths"]}
        H_full = float(cres["heldout_bits_per_char"][str(cres["chosen_order"])])
        R["entropy_bits_per_letter"] = {"literature": ent["literature"], "model_fragment": {str(k): v for k, v in frag.items()},
                                        "model_full_text": H_full,
                                        "plugin_conditional_entropies": cond,
                                        "context_aware_lower_bound": {str(k): v for k, v in ctx_lb.items()}}
        h_low = min(ent["literature"].values())

        # classic unicity
        cu = cfg["classic_unicity"]
        mono = I.log2_factorial(26)
        keys = {"monoalphabetic": mono}
        for k in cu["homophonic_key_sizes"]:
            keys[f"homophonic_{k}_symbols"] = k * L26
        for p in cu["vigenere_periods"]:
            keys[f"vigenere_p{p}_known_alphabet"] = p * L26
            keys[f"vigenere_p{p}_unknown_glyph_order"] = mono + p * L26
        for w in cu["columnar_widths"]:
            keys[f"columnar_w{w}_plus_monoalphabetic"] = I.log2_factorial(w) + mono
        scen = {"shannon_mid": ent["literature"]["shannon_mid"], "shannon_low": ent["literature"]["shannon_low"],
                "shannon_high": ent["literature"]["shannon_high"], "model_full_text": H_full,
                "model_fragment_13": frag[13], "model_fragment_32": frag[32]}
        R["classic_unicity"] = {name: {"key_bits": kb, **{f"U_{s}": I.unicity(kb, 26, h) for s, h in scen.items()}}
                                for name, kb in keys.items()}
        R["redundancy_bits_per_letter"] = {s: L26 - h for s, h in scen.items()}

        # pattern-specific estimates for every frozen variant
        R["variants"] = {}
        for cipher, path in cfg["transcriptions"].items():
            d = json.loads((ROOT / path).read_text())
            for v in d["variants"]:
                seq = v["glyph_ids"]
                N, S = len(seq), len(set(seq))
                cls = I.classes(seq)
                corr = I.coincidence_correction(cls, freqs)
                hN = frag[N]
                hC = ctx_lb[N]
                rows = {}
                for f in cfg["families"]:
                    lc = I.log2_compat(f["family"], seq, 26, f.get("param"))
                    c = 0.0 if f["family"] == "periodic_poly" else corr
                    row = {"log2_compatible": lc, "coincidence_correction_log2": c}
                    if lc == float("-inf"):
                        row.update(possible=False, verdict="impossible (more distinct symbols than letters)")
                    else:
                        e_low = I.log2_expected(lc, N, 26, h_low) + c
                        e_mod = I.log2_expected(lc, N, 26, hN) + c
                        e_ctx = I.log2_expected(lc, N, 26, hC) + c
                        row.update(possible=True, log2E_context_lower_bound=e_ctx,
                                   crossover_entropy=I.crossover_entropy(lc, N, 26, c),
                                   verdict_context_aware=verdict(e_ctx, e_mod),
                                   log2E={**{s: I.log2_expected(lc, N, 26, h) + c for s, h in ent["literature"].items()},
                                          "model_fragment": e_mod},
                                   log2E_grid={str(h): I.log2_expected(lc, N, 26, h) + c for h in ent["sensitivity_grid"]},
                                   verdict=verdict(e_low, e_mod))
                        tw = cfg["transposition_add_on"]["columnar_max_width"]
                        tk = I.log2_transposition_keys("columnar", N, tw)
                        ta = I.log2_transposition_keys("any", N)
                        row["with_columnar_transposition"] = {"log2_keys": tk, "log2E_low": e_low + tk, "log2E_model": e_mod + tk,
                                                              "verdict": verdict(e_low + tk, e_mod + tk),
                                                              "verdict_context_aware": verdict(e_ctx + tk, e_mod + tk)}
                        row["with_any_transposition"] = {"log2_keys": ta, "log2E_low": e_low + ta, "log2E_model": e_mod + ta,
                                                         "verdict": verdict(e_low + ta, e_mod + ta),
                                                         "verdict_context_aware": verdict(e_ctx + ta, e_mod + ta)}
                    rows[family_label(f)] = row
                R["variants"][v["variant_id"]] = {
                    "N": N, "distinct": S, "multiplicity": S / N, "classes": sorted(cls, reverse=True),
                    "model_fragment_entropy_used": hN, "context_lower_bound_used": hC, "families": rows,
                    "homophonic_critical_multiplicity": {s: (L26 - h) / L26 for s, h in [("shannon_low", h_low), ("model_fragment", hN)]},
                }

        # Z32 larger plaintext alphabets
        z32 = json.loads((ROOT / cfg["transcriptions"]["Z32"]).read_text())
        R["z32_alphabets"] = {}
        for v in z32["variants"]:
            seq = v["glyph_ids"]
            N = len(seq)
            hN, hC = frag[N], ctx_lb[N]
            out = {}
            for a in cfg["z32_alphabets"]:
                for fo in cfg["z32_other_fractions"]:
                    if (a["n_other"] == 0) != (fo == 0):
                        continue
                    fr = [(1 - fo) * p for p in freqs] + ([fo / a["n_other"]] * a["n_other"] if a["n_other"] else [])
                    corr = I.coincidence_correction(I.classes(seq), fr)
                    for fam in cfg["z32_alphabet_families"]:
                        lc = I.log2_compat(fam["family"], seq, a["m"], fam.get("param"))
                        key = f"{a['label']}|f={fo}|{family_label(fam)}"
                        if lc == float("-inf"):
                            out[key] = {"possible": False, "verdict": "impossible (more distinct symbols than plaintext symbols)"}
                            continue
                        h_lo = I.mixed_entropy(h_low, fo, max(a["n_other"], 1))
                        h_mo = I.mixed_entropy(hN, fo, max(a["n_other"], 1))
                        h_cx = I.mixed_entropy(hC, fo, max(a["n_other"], 1))
                        e_cx = I.log2_expected(lc, N, a["m"], h_cx) + corr
                        e_lo = I.log2_expected(lc, N, a["m"], h_lo) + corr
                        e_mo = I.log2_expected(lc, N, a["m"], h_mo) + corr
                        out[key] = {"possible": True, "m": a["m"], "other_fraction": fo, "log2_compatible": lc,
                                    "entropy_low": h_lo, "entropy_model": h_mo, "log2E_low": e_lo, "log2E_model": e_mo,
                                    "entropy_context_lower_bound": h_cx, "log2E_context_lower_bound": e_cx,
                                    "verdict": verdict(e_lo, e_mo), "verdict_context_aware": verdict(e_cx, e_mo)}
            R["z32_alphabets"][v["variant_id"]] = out

        # validation on control windows (Phase 2 blind test)
        rep = json.loads((ROOT / cfg["reproduce_result"]).read_text())["result"]
        blind = json.loads((ROOT / cfg["blind_result"]).read_text())["result"]["conditions"]
        kv = ROOT / cfg["keyviz_dir"]
        ct408 = read_grid(kv / cfg["z408"]["ct"])[:cfg["z408"]["solved_length"]]
        ct340 = read_grid(kv / cfg["z340"]["ct"])
        perm = rep["Z340"]["reading_order_permutation_0based"]
        ctr = "".join(ct340[i] for i in perm)
        val = {}
        for name, ct in [("Z408_as_written", ct408), ("Z340_reading_order", ctr)]:
            val[name] = {}
            for N in cfg["validation_window_lengths"]:
                es = []
                for s in range(len(ct) - N + 1):
                    w = list(ct[s:s + N])
                    lc = I.log2_compat("homophonic", w, 26)
                    es.append(I.log2_expected(lc, N, 26, frag[N]) + I.coincidence_correction(I.classes(w), freqs))
                es = np.array(es)
                val[name][str(N)] = {"windows": len(es), "median_log2E": float(np.median(es)), "min_log2E": float(es.min()),
                                     "share_E_gt_1": float((es > 0).mean()),
                                     "phase2_best_ge_truth_rate": blind[name][str(N)]["all_windows"]["best_ge_truth_rate"],
                                     "phase2_exact_rate": blind[name][str(N)]["all_windows"]["exact_rate"]}
            full = list(ct)
            lc = I.log2_compat("homophonic", full, 26)
            corr = I.coincidence_correction(I.classes(full), freqs)
            val[name]["full_text"] = {"N": len(full), "distinct": len(set(full)),
                                      "log2E_model_full_text": I.log2_expected(lc, len(full), 26, H_full) + corr,
                                      "log2E_shannon_high": I.log2_expected(lc, len(full), 26, ent["literature"]["shannon_high"]) + corr}
        R["validation"] = val


if __name__ == "__main__":
    main()
