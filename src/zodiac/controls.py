"""Loaders for the published Z408/Z340 control data and the Z340 reading-order reconstruction.

The Z340 reconstruction follows the procedure stated in the text of Oranchak, Blake & Van Eycke,
arXiv:2403.17350v1 (sections quoted in configs/phase2/reproduce.yaml):
  1. Split the 20 x 17 grid into section 1 (rows 1-9), section 2 (rows 10-18), rows 19-20.
  2. Correction for a skipped symbol: circularly right-shift the segment whose plaintext is
     RATENYRNOSRVSH within the row whose plaintext is IERRATENYRNOSRVSH.
  3. Section 2: the cells whose plaintext reads LIFEIS are ignored during transposition.
  4. Sections 1 and 2: (1, 2)-decimation of a 9 x 17 grid.
  5. The ignored LIFEIS cells are placed at the end of section 2 (the paper: placement is subjective).
  6. Rows 19-20: as written, with reversed words (the paper, Figure 41). Word boundaries are a
     reading judgment, so this step is recovered from the published reading order and reported,
     not derived.
Locations in steps 2, 3 are found by searching the published plaintext for the strings the paper
quotes; no position is typed by hand.
"""
from __future__ import annotations

import json
import re
from pathlib import Path
from typing import Dict, List

from .transposition import decimation_order, reversal_segments

ROWS, COLS = 20, 17


def read_grid(path: Path) -> str:
    raw = path.read_bytes().decode("ascii")
    return "".join(r for r in re.split(r"\r?\n", raw) if r != "")


def parse_key_js(path: Path) -> Dict[str, Dict[str, List[str]]]:
    """Explicit keys (letter -> symbols) from the key-visualizer's assets_data.js."""
    txt = path.read_text()
    out = {}
    for name in ["letters408", "letters340"]:
        m = re.search(r'"%s"\s*:\s*(\{.*?\})' % name, txt, re.S)
        out[name] = json.loads(m.group(1))
    return out


def invert_key(letter_to_symbols: Dict[str, List[str]]) -> Dict[str, List[str]]:
    """symbol -> letters (a well-formed key has exactly one letter per symbol)."""
    out: Dict[str, List[str]] = {}
    for letter, syms in letter_to_symbols.items():
        for s in syms:
            out.setdefault(s, []).append(letter)
    return out


def z340_reading_order(pt_written: str, pt_reading_published: str, shift_line_pt: str, shift_segment_pt: str,
                       ignored_pt: str) -> Dict:
    """Permutation `perm` with reading[i] = written[perm[i]], plus a log of each step."""
    n = ROWS * COLS
    assert len(pt_written) == n
    log: Dict = {}
    written = list(range(n))  # cell contents after corrections, as indices into the original grid

    # step 2: skipped-symbol correction
    rows = [pt_written[r * COLS:(r + 1) * COLS] for r in range(ROWS)]
    hits = [r for r, s in enumerate(rows) if s == shift_line_pt]
    if len(hits) != 1:
        raise ValueError(f"shift line found {len(hits)} times")
    r = hits[0]
    start = shift_line_pt.find(shift_segment_pt)
    if start < 0:
        raise ValueError("shift segment not in line")
    a, b = r * COLS + start, r * COLS + start + len(shift_segment_pt)
    seg = written[a:b]
    written[a:b] = seg[-1:] + seg[:-1]
    log["shift"] = {"row_1based": r + 1, "cols_1based": [start + 1, start + len(shift_segment_pt)]}
    corrected_pt = "".join(pt_written[i] for i in written)

    # step 3: ignored cells in section 2
    s2_lo, s2_hi = 9 * COLS, 18 * COLS
    sec2 = corrected_pt[s2_lo:s2_hi]
    if sec2.count(ignored_pt) != 1:
        raise ValueError("ignored string not unique in section 2")
    ig = sec2.find(ignored_pt)
    skip = list(range(ig, ig + len(ignored_pt)))
    log["ignored"] = {"row_1based": 10 + ig // COLS, "cols_1based": [ig % COLS + 1, ig % COLS + len(ignored_pt)]}

    perm: List[int] = []
    for base, sk in [(0, []), (s2_lo, skip)]:
        order = decimation_order(9, COLS, 1, 2, skip=sk)
        perm += [written[base + c] for c in order]
        if sk:
            perm += [written[base + c] for c in sk]  # step 5: placed at end of section 2

    # step 6: rows 19-20, explained as reversals of the as-written order
    tail_written = corrected_pt[18 * COLS:]
    tail_pub = pt_reading_published[18 * COLS:]
    segs = reversal_segments(tail_written, tail_pub)
    tail_idx = written[18 * COLS:]
    for s, e, rev in segs:
        part = tail_idx[s:e]
        perm += part[::-1] if rev else part
    log["rows19_20_segments"] = [{"start_1based": s + 18 * COLS + 1, "end_1based": e + 18 * COLS,
                                  "reversed": rev} for s, e, rev in segs]
    assert sorted(perm) == list(range(n))
    return {"perm": perm, "log": log}
