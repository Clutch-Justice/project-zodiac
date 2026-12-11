"""Glyph segmentation and measurement on binarised images (numpy only)."""
from __future__ import annotations

from collections import deque
from typing import Dict, List, Tuple

import numpy as np


def otsu_threshold(values: np.ndarray) -> float:
    """Otsu threshold on 0..255 values."""
    hist, _ = np.histogram(values.ravel(), bins=256, range=(0, 256))
    total = hist.sum()
    w = np.cumsum(hist)
    mu = np.cumsum(hist * np.arange(256))
    mu_t = mu[-1]
    with np.errstate(divide="ignore", invalid="ignore"):
        between = (mu_t * w / total - mu) ** 2 / (w * (total - w))
    between[~np.isfinite(between)] = -1
    return float(np.argmax(between))


def components(mask: np.ndarray, connectivity: int = 8) -> List[List[Tuple[int, int]]]:
    """Connected components of True pixels as lists of (y, x)."""
    h, w = mask.shape
    seen = np.zeros_like(mask, dtype=bool)
    nbrs = [(-1, 0), (1, 0), (0, -1), (0, 1)]
    if connectivity == 8:
        nbrs += [(-1, -1), (-1, 1), (1, -1), (1, 1)]
    out = []
    for y0, x0 in zip(*np.nonzero(mask)):
        if seen[y0, x0]:
            continue
        comp = []
        q = deque([(y0, x0)])
        seen[y0, x0] = True
        while q:
            y, x = q.popleft()
            comp.append((y, x))
            for dy, dx in nbrs:
                ny, nx = y + dy, x + dx
                if 0 <= ny < h and 0 <= nx < w and mask[ny, nx] and not seen[ny, nx]:
                    seen[ny, nx] = True
                    q.append((ny, nx))
        out.append(comp)
    return out


def segment_columns(mask: np.ndarray, expected: int, max_gap: int, min_pixels: int) -> Tuple[List[Tuple[int, int]], int]:
    """Split a row mask into `expected` glyph column-spans.

    Components smaller than min_pixels are ignored when building the column profile. Ink column
    runs separated by gaps <= g are merged; g is increased from 0 until exactly `expected` spans
    remain. Returns (spans, g). Raises if no g in [0, max_gap] gives the expected count.
    """
    keep = np.zeros_like(mask)
    for c in components(mask):
        if len(c) >= min_pixels:
            ys, xs = zip(*c)
            keep[list(ys), list(xs)] = True
    cols = keep.any(0)
    runs, s = [], None
    for i, v in enumerate(cols):
        if v and s is None:
            s = i
        if not v and s is not None:
            runs.append((s, i)); s = None
    if s is not None:
        runs.append((s, len(cols)))
    for g in range(0, max_gap + 1):
        merged = [list(runs[0])] if runs else []
        for a, b in runs[1:]:
            if a - merged[-1][1] <= g:
                merged[-1][1] = b
            else:
                merged.append([a, b])
        if len(merged) == expected:
            return [tuple(m) for m in merged], g
        if len(merged) < expected:
            break
    raise ValueError(f"could not segment into {expected} glyphs (raw runs={len(runs)})")


def measure(mask: np.ndarray, gray: np.ndarray) -> Dict:
    """Shape measurements of one glyph (mask = ink pixels, tight crop)."""
    h, w = mask.shape
    ink = int(mask.sum())
    comps = components(mask, 8)
    # holes: background components (4-connected) not touching the border
    bg = components(~mask, 4)
    holes = [c for c in bg if not any(y in (0, h - 1) or x in (0, w - 1) for y, x in c)]
    big_holes = [c for c in holes if len(c) >= max(4, 0.01 * h * w)]
    return {
        "bbox_w": w, "bbox_h": h, "aspect_w_over_h": w / h if h else float("nan"),
        "ink_pixels": ink, "ink_fraction_of_bbox": ink / (w * h),
        "n_components": len(comps),
        "component_sizes": sorted((len(c) for c in comps), reverse=True)[:5],
        "n_holes": len(big_holes),
        "hole_sizes": sorted((len(c) for c in big_holes), reverse=True)[:5],
        "mean_ink_luminance": float(gray[mask].mean()) if ink else float("nan"),
    }


def normalise(mask: np.ndarray, size: int) -> np.ndarray:
    """Scale a tight glyph mask into a size x size box preserving aspect ratio, centred."""
    h, w = mask.shape
    scale = (size - 2) / max(h, w)
    nh, nw = max(1, round(h * scale)), max(1, round(w * scale))
    ys = (np.arange(nh) / scale).astype(int).clip(0, h - 1)
    xs = (np.arange(nw) / scale).astype(int).clip(0, w - 1)
    small = mask[np.ix_(ys, xs)]
    out = np.zeros((size, size), dtype=bool)
    oy, ox = (size - nh) // 2, (size - nw) // 2
    out[oy:oy + nh, ox:ox + nw] = small
    return out


def similarity(a: np.ndarray, b: np.ndarray, max_shift: int = 2) -> float:
    """Best IoU of two normalised masks over small integer shifts."""
    best = 0.0
    for dy in range(-max_shift, max_shift + 1):
        for dx in range(-max_shift, max_shift + 1):
            bb = np.roll(np.roll(b, dy, 0), dx, 1)
            inter = np.logical_and(a, bb).sum()
            union = np.logical_or(a, bb).sum()
            if union:
                best = max(best, inter / union)
    return float(best)
