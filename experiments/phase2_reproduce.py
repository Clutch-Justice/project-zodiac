"""Phase 2: reproduce the published Z408 and Z340 decryptions end to end.

Z408: apply the published key (key-visualizer assets_data.js) to each published ciphertext and
compare with each published plaintext. Z340: apply the key, then the transposition stated in the
paper's text (src/zodiac/controls.py), and compare with both published reading-order texts.
Nothing is corrected; every mismatch is listed.
"""
from __future__ import annotations

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))
from zodiac.controls import invert_key, parse_key_js, read_grid, z340_reading_order  # noqa: E402
from zodiac.runmeta import ROOT, Run, load_config, parse_args  # noqa: E402


def decrypt(ct, sym2letters):
    out, ambiguous, missing = [], [], []
    for i, c in enumerate(ct):
        ls = sym2letters.get(c)
        if not ls:
            out.append("?"); missing.append(i + 1)
        else:
            out.append(ls[0] if len(ls) == 1 else "?")
            if len(ls) > 1:
                ambiguous.append(i + 1)
    return "".join(out), ambiguous, missing


def mism(a, b, limit=None):
    d = [{"pos_1based": i + 1, "got": x, "published": y} for i, (x, y) in enumerate(zip(a, b)) if x != y]
    return {"n": len(d), "length_equal": len(a) == len(b), "list": d if limit is None else d[:limit]}


def main() -> None:
    args = parse_args()
    cfg = load_config(args.config)
    with Run("phase2_reproduce", args, cfg) as run:
        R = run.result
        R["label"] = "OBSERVATION (published key and stated method applied; no corrections)"
        kv, az = ROOT / cfg["keyviz_dir"], ROOT / cfg["azdecrypt_dir"]
        keys = parse_key_js(kv / cfg["key_js"])
        tail = cfg["z408_unsolved_tail_start"] - 1

        # Z408
        f = cfg["files"]["Z408"]
        k408 = invert_key(keys["letters408"])
        R["Z408"] = {"key_symbols": len(k408), "key_symbols_with_multiple_letters": {s: v for s, v in k408.items() if len(v) > 1}}
        for ct_name, ct_file in [("keyviz_ct", kv / f["ct"]), ("azdecrypt_ct", az / f["az_ct"])]:
            ct = read_grid(ct_file)
            pt, amb, miss = decrypt(ct, k408)
            R["Z408"][ct_name] = {"length": len(ct), "ambiguous_positions": amb, "unkeyed_positions": miss}
            for pt_name, pt_file in [("vs_keyviz_pt", kv / f["pt_written"]), ("vs_azdecrypt_pt", az / f["az_pt"])]:
                pub = read_grid(pt_file)
                R["Z408"][ct_name][pt_name] = {"solved_part": mism(pt[:tail], pub[:tail]),
                                               "unsolved_tail": mism(pt[tail:], pub[tail:])["n"]}

        # Z340
        f = cfg["files"]["Z340"]
        m = cfg["z340_method"]
        k340 = invert_key(keys["letters340"])
        ct = read_grid(kv / f["ct"])
        pt, amb, miss = decrypt(ct, k340)
        pub_written = read_grid(kv / f["pt_written"])
        pub_reading = read_grid(kv / f["pt_reading"])
        rec = z340_reading_order(pub_written, pub_reading, m["shift_line_pt"], m["shift_segment_pt"], m["ignored_pt"])
        perm = rec["perm"]
        ct_read = "".join(ct[i] for i in perm)
        pt_read = "".join(pt[i] for i in perm)
        sec = {"section1_rows1_9": (0, 153), "section2_rows10_18": (153, 306), "rows19_20": (306, 340)}
        R["Z340"] = {
            "key_symbols": len(k340), "ambiguous_positions": amb, "unkeyed_positions": miss,
            "ct_keyviz_equals_azdecrypt": ct == read_grid(az / f["az_ct"]),
            "decrypt_vs_published_written_order": {"keyviz": mism(pt, pub_written), "azdecrypt": mism(pt, read_grid(az / f["az_pt_written"]))},
            "transposition_steps": rec["log"],
            "reading_order_ct_vs_keyviz": {k: mism(ct_read[a:b], read_grid(kv / f["ct_reading"])[a:b]) for k, (a, b) in sec.items()},
            "reading_order_pt_vs_keyviz": {k: mism(pt_read[a:b], pub_reading[a:b]) for k, (a, b) in sec.items()},
            "reading_order_pt_vs_azdecrypt": {k: mism(pt_read[a:b], read_grid(az / f["az_pt_reading"])[a:b]) for k, (a, b) in sec.items()},
            "derived_vs_recovered": {
                "section1": "derived from the stated rule alone",
                "section2": "derived from the stated rule plus the two corrections the paper states; LIFEIS placement follows the published file (paper: subjective)",
                "rows19_20": "segments recovered from the published reading order (paper: reversed words); not an independent derivation"},
            "reading_order_plaintext": pt_read,
        }
        # without the stated corrections (rule only), how much of section 2 reads correctly?
        from zodiac.transposition import decimation_order
        plain = "".join(pt[153 + c] for c in decimation_order(9, 17, 1, 2))
        R["Z340"]["section2_rule_only_mismatches_vs_keyviz"] = mism(plain, pub_reading[153:306])["n"]
        R["Z340"]["reading_order_permutation_0based"] = perm


if __name__ == "__main__":
    main()
