"""Phase 1: segment Z13 and Z32 cipher lines into glyphs, save crops, measure them, and score
pairwise shape similarity against positive controls (undisputed repeats) and different-glyph pairs.

Outputs: results/phase1/glyph_extract.json, results/phase1/glyphs/<cipher>_<pos>.png (colour crop),
<cipher>_<pos>_mask.png (binary), <cipher>_sheet.png (contact sheet).
"""
from __future__ import annotations

import itertools
import sys
from pathlib import Path

import numpy as np
from PIL import Image, ImageDraw

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))
from zodiac import glyphs as G  # noqa: E402
from zodiac.runmeta import ROOT, Run, load_config, parse_args, sha256_file  # noqa: E402


def contact_sheet(crops, path, tile=160):
    n = len(crops)
    cols = min(n, 11)
    rows = (n + cols - 1) // cols
    sheet = Image.new("RGB", (cols * tile, rows * (tile + 18)), "white")
    d = ImageDraw.Draw(sheet)
    for i, im in enumerate(crops):
        t = im.copy()
        t.thumbnail((tile - 8, tile - 8), Image.NEAREST if max(im.size) < tile else Image.LANCZOS)
        if max(im.size) < tile / 2:
            f = (tile - 8) // max(im.size)
            t = im.resize((im.width * f, im.height * f), Image.NEAREST)
        x, y = (i % cols) * tile, (i // cols) * (tile + 18)
        sheet.paste(t, (x + (tile - t.width) // 2, y + 18 + (tile - t.height) // 2))
        d.text((x + 4, y + 2), f"#{i + 1}", fill="black")
    sheet.save(path)


def main() -> None:
    args = parse_args()
    cfg = load_config(args.config)
    gdir = ROOT / cfg["glyph_dir"]
    gdir.mkdir(parents=True, exist_ok=True)
    size = cfg["normalised_size"]
    with Run("phase1_glyph_extract", args, cfg) as run:
        R = run.result
        R["label"] = "OBSERVATION (image measurement)"
        for cipher, spec in cfg["sources"].items():
            src = ROOT / spec["file"]
            sha = sha256_file(src)
            if sha != spec["sha256"]:
                raise ValueError(f"{src} hash mismatch")
            img = Image.open(src).convert("RGB")
            arr = np.asarray(img).astype(float)
            gray = arr.mean(2)
            glyph_records, norms, crops = [], [], []
            pos = 0
            rows_info = []
            for row in spec["rows"]:
                x0, y0, x1, y1 = row["box"]
                g = gray[y0:y1, x0:x1]
                t = G.otsu_threshold(g)
                mask = g < t
                min_px = max(3, int(cfg["segmentation"]["min_component_pixels_fraction"] * mask.sum()))
                spans, gap = G.segment_columns(mask, row["expected"], cfg["segmentation"]["max_merge_gap_px"], min_px)
                rows_info.append({"box": row["box"], "otsu_threshold": t, "merge_gap_used": gap,
                                  "min_component_pixels": min_px, "n_glyphs": len(spans)})
                for a, b in spans:
                    pos += 1
                    sub = mask[:, a:b].copy()
                    # drop specks below min_px but record them
                    specks = [c for c in G.components(sub) if len(c) < min_px]
                    for c in specks:
                        ys, xs = zip(*c); sub[list(ys), list(xs)] = False
                    ys = np.nonzero(sub.any(1))[0]
                    ty0, ty1 = int(ys[0]), int(ys[-1]) + 1
                    tight = sub[ty0:ty1]
                    tg = g[ty0:ty1, a:b]
                    m = G.measure(tight, tg)
                    gx0, gy0 = x0 + a, y0 + ty0
                    m.update(position=pos, bbox_in_source=[gx0, gy0, gx0 + (b - a), gy0 + (ty1 - ty0)],
                             specks_removed=len(specks), speck_sizes=[len(c) for c in specks][:5])
                    pad = 6 if cipher == "Z32" else 2
                    crop = img.crop((gx0 - pad, gy0 - pad, gx0 + (b - a) + pad, gy0 + (ty1 - ty0) + pad))
                    crop.save(gdir / f"{cipher}_{pos:02d}.png")
                    Image.fromarray((~tight * 255).astype(np.uint8)).save(gdir / f"{cipher}_{pos:02d}_mask.png")
                    crops.append(crop)
                    glyph_records.append(m)
                    norms.append(G.normalise(tight, size))
            contact_sheet(crops, gdir / f"{cipher}_sheet.png")
            n = len(norms)
            sim = np.zeros((n, n))
            for i, j in itertools.combinations(range(n), 2):
                sim[i, j] = sim[j, i] = G.similarity(norms[i], norms[j])
            np.fill_diagonal(sim, 1.0)
            pos_pairs = [tuple(p) for p in cfg["positive_control_pairs"][cipher]]
            q_pairs = [tuple(p) for p in cfg["questioned_pairs"][cipher]]
            special = set(pos_pairs) | set(q_pairs)
            diff = [sim[i - 1, j - 1] for i, j in itertools.combinations(range(1, n + 1), 2) if (i, j) not in special]
            pos_s = {f"{i}-{j}": sim[i - 1, j - 1] for i, j in pos_pairs}
            q_s = {}
            for i, j in q_pairs:
                s = sim[i - 1, j - 1]
                q_s[f"{i}-{j}"] = {
                    "similarity": s,
                    "fraction_of_different_glyph_pairs_at_or_above": float(np.mean(np.array(diff) >= s)),
                    "min_positive_control": min(pos_s.values()),
                    "at_or_above_min_positive_control": s >= min(pos_s.values()),
                }
            # nearest neighbour of each glyph
            nn = []
            for i in range(n):
                row = sim[i].copy(); row[i] = -1
                j = int(np.argmax(row))
                nn.append({"position": i + 1, "nearest": j + 1, "similarity": float(row[j])})
            # Colour of ink vs auxiliary marks: mean RGB of the darkest 20% of pixels in each box.
            def dark_rgb(box):
                x0_, y0_, x1_, y1_ = box
                sub = arr[y0_:y1_, x0_:x1_].reshape(-1, 3)
                lum = sub.mean(1)
                sel = sub[lum <= np.percentile(lum, 20)]
                r_, g_, b_ = sel.mean(0)
                return {"mean_rgb_darkest20": [float(r_), float(g_), float(b_)], "blue_minus_red": float(b_ - r_),
                        "luminance": float(sel.mean())}
            ink_cols = [dark_rgb(gr["bbox_in_source"]) for gr in glyph_records]
            ink_bmr = [c["blue_minus_red"] for c in ink_cols]
            aux = {}
            for mk in cfg.get("aux_marks", {}).get(cipher, []):
                d = dark_rgb(mk["box"])
                d["box"] = mk["box"]
                d["glyph_ink_blue_minus_red_min"] = float(min(ink_bmr))
                d["glyph_ink_blue_minus_red_median"] = float(np.median(ink_bmr))
                d["below_all_glyph_ink"] = d["blue_minus_red"] < min(ink_bmr)
                aux[mk["name"]] = d
            for gr, c in zip(glyph_records, ink_cols):
                gr["ink_colour"] = c
            R[cipher] = {
                "aux_marks": aux,
                "source_file": spec["file"], "source_sha256": sha, "image_size": list(img.size),
                "rows": rows_info, "n_glyphs": n, "glyphs": glyph_records,
                "similarity_matrix": sim.round(4).tolist(),
                "positive_controls": pos_s,
                "different_glyph_pairs": {"n": len(diff), "mean": float(np.mean(diff)),
                                          "p95": float(np.percentile(diff, 95)), "max": float(np.max(diff))},
                "questioned_pairs": q_s,
                "nearest_neighbours": nn,
                "glyph_height_px_median": float(np.median([g["bbox_h"] for g in glyph_records])),
            }


if __name__ == "__main__":
    main()
