"""Phase 1: build the symbol database and the frozen transcription variants.

Inputs: configs/phase1/symbols.yaml (hand-authored glyph descriptions, canonical readings, disputes),
results/phase1/glyph_extract.json (measurements), results/phase1/control_verify.json (Z408/Z340).
Outputs: transcriptions/symbols.json, transcriptions/Z13.json, transcriptions/Z32.json,
transcriptions/Z408.json, transcriptions/Z340.json, results/phase1/build_transcriptions.json.
"""
from __future__ import annotations

import itertools
import json
import re
import sys
from collections import Counter
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))
from zodiac import stats as S  # noqa: E402
from zodiac.runmeta import ROOT, Run, load_config, now_iso, parse_args, sha256_file  # noqa: E402

TDIR = ROOT / "transcriptions"


def read_grid(path: Path) -> str:
    return "".join(r for r in re.split(r"\r?\n", path.read_bytes().decode("ascii")) if r)


def apply(seq, positions_map, dispute):
    """Apply one dispute op. positions_map[i] = original 1-based position of seq[i]."""
    seq, pm = list(seq), list(positions_map)
    if dispute["op"] == "split":
        for p, nid in zip(dispute["positions"], dispute["new_ids"]):
            seq[pm.index(p)] = nid
    elif dispute["op"] == "merge":
        for p in dispute["positions"]:
            seq[pm.index(p)] = dispute["into"]
    elif dispute["op"] == "delete":
        for p in dispute["positions"]:
            i = pm.index(p); del seq[i]; del pm[i]
    else:
        raise ValueError(dispute["op"])
    return seq, pm


def main() -> None:
    args = parse_args()
    cfg = load_config(args.config)
    GE = json.loads((ROOT / cfg["glyph_extract"]).read_text())
    CV = json.loads((ROOT / cfg["control_verify"]).read_text())
    ge = GE["result"]
    glyphs = cfg["glyphs"]
    pub = cfg["published_transcriptions"]
    TDIR.mkdir(exist_ok=True)
    with Run("phase1_build_transcriptions", args, cfg) as run:
        R = run.result
        provenance = {"built_by": "experiments/phase1_build_transcriptions.py", "config": str(args.config),
                      "config_hash": run.meta["config_hash"], "git_commit": run.meta["git"]["commit"],
                      "built_utc": now_iso(), "glyph_extract_result": cfg["glyph_extract"]}

        # ---- canonical vs published transcription ----
        checks = {}
        for c in ["Z13", "Z32"]:
            canon = cfg["canonical"][c]
            unknown = [g for g in canon if g not in glyphs]
            if unknown:
                raise ValueError(f"{c}: undefined glyph ids {unknown}")
            ascii_str = "".join(glyphs[g]["ascii"] for g in canon)
            published = read_grid(ROOT / pub[c])
            checks[c] = {"canonical_ascii": ascii_str, "published_ascii": published,
                         "canonical_matches_published_exactly": ascii_str == published,
                         "isomorph_pattern_matches_published": S.pattern(canon) == S.pattern(published),
                         "n_glyphs_measured": ge[c]["n_glyphs"], "length": len(canon)}
            if ge[c]["n_glyphs"] != len(canon):
                raise ValueError(f"{c}: measured {ge[c]['n_glyphs']} glyphs, canonical has {len(canon)}")
        R["canonical_checks"] = checks

        # ---- variants ----
        variant_summary = {}
        for c in ["Z13", "Z32"]:
            canon = cfg["canonical"][c]
            disputes = cfg["disputes"][c]
            variants = []
            names = sorted(disputes)
            for r in range(len(names) + 1):
                for combo in itertools.combinations(names, r):
                    seq, pm = list(canon), list(range(1, len(canon) + 1))
                    for name in combo:
                        seq, pm = apply(seq, pm, disputes[name])
                    vid = f"{c}.canonical" if not combo else f"{c}." + "+".join(combo)
                    d = S.describe(seq)
                    variants.append({
                        "variant_id": vid,
                        "disputes_applied": list(combo),
                        "justification": [disputes[n]["justification"] for n in combo] or
                                         ["Reading of each glyph as drawn; matches published AZdecrypt transcription "
                                          f"({pub['citation']}) and the visual examination in configs/phase1/symbols.yaml."],
                        "glyph_ids": seq,
                        "source_positions_1based": pm,
                        "ascii": "".join(glyphs[g]["ascii"] for g in seq) if all(g in glyphs for g in seq) else None,
                        "length": d["length"], "distinct": d["distinct"], "profile": d["profile"],
                        "equality_classes_1based": d["equality_classes_1based"],
                    })
            doc = {"cipher": c, "status": "FROZEN at end of Phase 1",
                   "source_image": ge[c]["source_file"], "source_sha256": ge[c]["source_sha256"],
                   "provenance": provenance, "published_comparison": checks[c],
                   "variants": variants, "not_adopted": cfg["not_adopted"][c]}
            (TDIR / f"{c}.json").write_text(json.dumps(doc, indent=2) + "\n")
            variant_summary[c] = [{k: v[k] for k in ["variant_id", "length", "distinct", "profile"]} for v in variants]
        R["variants"] = variant_summary

        # ---- symbol database ----
        conv = {c: read_grid(ROOT / pub[c]) for c in ["Z408", "Z340"]}
        db = {}
        for gid, g in glyphs.items():
            entry = dict(g)
            entry["glyph_id"] = gid
            for c in ["Z13", "Z32"]:
                pos = [i + 1 for i, x in enumerate(cfg["canonical"][c]) if x == gid]
                entry.setdefault("canonical_positions_1based", {})[c] = pos
                entry.setdefault("frequency", {})[c] = len(pos)
                entry.setdefault("measurements", {})[c] = [
                    {k: ge[c]["glyphs"][p - 1][k] for k in
                     ["position", "bbox_in_source", "bbox_w", "bbox_h", "ink_fraction_of_bbox", "n_components",
                      "n_holes", "hole_sizes", "mean_ink_luminance", "ink_colour"] if k in ge[c]["glyphs"][p - 1]}
                    for p in pos]
            entry["ascii_code_count_in_controls"] = {
                c: conv[c].count(g["ascii"]) for c in ["Z408", "Z340"]}
            entry["ascii_code_count_note"] = ("Counts of the same ASCII code in the published AZdecrypt Z408/Z340 "
                                              "transcriptions. Same code is the transcriber's convention, NOT a verified "
                                              "same glyph shape (ASSUMPTION; glyph-image check pending, Phase 1 task P1-T04).")
            db[gid] = entry
        for c, d in cfg["disputes"].items():
            for name, dsp in d.items():
                for nid in dsp.get("new_ids", []):
                    p = dsp["positions"][dsp["new_ids"].index(nid)]
                    db[nid] = {"glyph_id": nid, "variant_only": f"{c}.{name}", "split_from": cfg["canonical"][c][p - 1],
                               "canonical_positions_1based": {c: [p]}, "ascii": None,
                               "measurements": {c: [{k: ge[c]["glyphs"][p - 1][k] for k in
                                                     ["position", "bbox_w", "bbox_h", "ink_fraction_of_bbox",
                                                      "n_holes", "hole_sizes"]}]}}
        sym_doc = {"provenance": provenance,
                   "label_note": "Descriptions (shape, orientation, fill, internal, ambiguity, other_correspondence) are "
                                 "visual examination by the examiner; numbers are computed.",
                   "glyphs": db}
        (TDIR / "symbols.json").write_text(json.dumps(sym_doc, indent=2) + "\n")
        R["n_glyph_ids"] = len(db)

        # ---- control ciphers ----
        cv = CV["result"]
        for c in ["Z408", "Z340"]:
            doc = {"cipher": c, "status": "FROZEN at end of Phase 1", "provenance": provenance,
                   "sources": {"keyviz": CV["config"]["published"]["keyviz"]["citation"],
                               "azdecrypt": CV["config"]["published"]["azdecrypt"]["citation"],
                               "paper": CV["config"]["paper"]["citation"]},
                   "comparison_summary": cv["summary"][c],
                   "ciphertext_azdecrypt": conv[c]}
            if c == "Z408":
                dis = cv["z408_ct_disagreements"]
                doc["variants"] = [
                    {"variant_id": "Z408.keyviz", "basis": "Oranchak key-visualizer transcription and key",
                     "ct_differs_from_azdecrypt_at": [d["pos_1based"] for d in dis],
                     "key_symbol_7": "S"},
                    {"variant_id": "Z408.azdecrypt", "basis": "AZdecrypt transcription and plaintext",
                     "key_symbol_7": "A"},
                ]
                doc["unresolved"] = [
                    {"issue": "ciphertext glyph at position 106 (row 7, col 4)",
                     "readings": {d_: dis[0][f"{d_}_symbol"] for d_ in ["keyviz", "azdecrypt", "prior"]},
                     "resolve_by": "image of Z408 (Phase 2 positive-control task P2-T00)"},
                    {"issue": "key letter for symbol '7' (3 occurrences)",
                     "readings": {"keyviz": "S", "azdecrypt": "A"},
                     "note": "No single letter fits all three plaintext contexts; consistent with an encipherment error in Z408. Not corrected."},
                ]
                doc["unsolved_tail_from_position"] = CV["config"]["z408_unsolved_tail_start"]
            else:
                doc["variants"] = [{"variant_id": "Z340.published", "basis": "keyviz and azdecrypt agree exactly"}]
            (TDIR / f"{c}.json").write_text(json.dumps(doc, indent=2) + "\n")
        R["transcription_file_sha256"] = {p.name: sha256_file(p) for p in sorted(TDIR.glob("*.json"))}


if __name__ == "__main__":
    main()
