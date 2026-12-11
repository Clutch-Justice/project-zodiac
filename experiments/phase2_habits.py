"""Phase 2: construction habits of Z408 and Z340 from the published solutions.

Homophone counts per letter, homophone cycling, repetition avoidance, key conflicts (errors),
filler and transposition structure. Nulls redraw only the choice of homophone (src/zodiac/habits.py).
"""
from __future__ import annotations

import json
import sys
from collections import Counter
from pathlib import Path

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))
from zodiac import habits as H  # noqa: E402
from zodiac.controls import read_grid  # noqa: E402
from zodiac.runmeta import ROOT, Run, load_config, parse_args  # noqa: E402


def profile(ct, pt, eng_freq, rng, cfg, orders):
    sets = H.homophone_sets(ct, pt)
    counts = Counter(pt)
    letters = sorted(sets)
    out = {
        "length": len(ct), "distinct_symbols": len(set(ct)), "letters_used": len(letters),
        "letters_not_used": sorted(set("ABCDEFGHIJKLMNOPQRSTUVWXYZ") - set(letters)),
        "homophones_per_letter": {L: len(sets[L]) for L in letters},
        "plaintext_letter_counts": {L: counts[L] for L in letters},
        "spearman_homophones_vs_english_freq": H.spearman([len(sets[L]) for L in letters], [eng_freq[L] for L in letters]),
        "spearman_homophones_vs_own_plaintext_freq": H.spearman([len(sets[L]) for L in letters], [counts[L] for L in letters]),
        "multiplicity_symbols_per_length": len(set(ct)) / len(ct),
        "key_conflicts": H.conflicts(ct, pt),
    }
    out["orders"] = {}
    for name, (c, p) in orders.items():
        seqs = H.letter_sequences(c, p)
        out["orders"][name] = {
            "cycling": H.cycle_null(seqs, rng, cfg["null_samples"], cfg["cycle_min_homophones"]),
            "cycling_per_letter": H.cycle_stats(seqs, cfg["cycle_min_homophones"]),
            "repetition": H.repeat_null(c, p, rng, cfg["null_samples"], cfg["repeat_window"]),
        }
    return out


def main() -> None:
    args = parse_args()
    cfg = load_config(args.config)
    rng = np.random.default_rng(args.seed)
    with Run("phase2_habits", args, cfg) as run:
        R = run.result
        R["label"] = "OBSERVATION (computed from published solutions); p-values are empirical, uncorrected"
        eng = json.loads((ROOT / cfg["corpus_result"]).read_text())["result"]["train_letter_freq"]
        rep = json.loads((ROOT / cfg["reproduce_result"]).read_text())["result"]
        kv, az = ROOT / cfg["keyviz_dir"], ROOT / cfg["azdecrypt_dir"]

        n = cfg["z408"]["solved_length"]
        ct, pt = read_grid(kv / cfg["z408"]["ct"])[:n], read_grid(kv / cfg["z408"]["pt"])[:n]
        R["Z408"] = profile(list(ct), list(pt), eng, rng, cfg, {"as_written": (list(ct), list(pt))})
        R["Z408"]["unsolved_tail_symbols"] = len(read_grid(kv / cfg["z408"]["ct"])) - n
        act, apt = read_grid(az / cfg["z408"]["az_ct"])[:n], read_grid(az / cfg["z408"]["az_pt"])[:n]
        R["Z408"]["azdecrypt_variant_key_conflicts"] = H.conflicts(list(act), list(apt))
        R["Z408"]["source_disagreements"] = rep["Z408"]["keyviz_ct"]["vs_azdecrypt_pt"]["solved_part"]["n"]

        ct, pt = read_grid(kv / cfg["z340"]["ct"]), read_grid(kv / cfg["z340"]["pt"])
        perm = rep["Z340"]["reading_order_permutation_0based"]
        ctr, ptr = [ct[i] for i in perm], [pt[i] for i in perm]
        R["Z340"] = profile(list(ct), list(pt), eng, rng, cfg,
                            {"as_written": (list(ct), list(pt)), "reading_order": (ctr, ptr)})
        st = rep["Z340"]["transposition_steps"]
        R["Z340"]["transposition"] = {
            "sections": "rows 1-9 and 10-18: (1,2)-decimation; rows 19-20: as written with reversed segments",
            "symbols_displaced_by_skip_correction": st["shift"]["cols_1based"][1] - st["shift"]["cols_1based"][0] + 1,
            "symbols_ignored_in_section2": st["ignored"]["cols_1based"][1] - st["ignored"]["cols_1based"][0] + 1,
            "rows19_20_segments": len(st["rows19_20_segments"]),
            "rows19_20_reversed_segments": sum(s["reversed"] for s in st["rows19_20_segments"]),
            "section2_rule_only_mismatches": rep["Z340"]["section2_rule_only_mismatches_vs_keyviz"],
        }


if __name__ == "__main__":
    main()
