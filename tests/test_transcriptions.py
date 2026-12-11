"""Integrity checks on the frozen Phase 1 transcriptions (skipped until they are built)."""
import json
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))
sys.path.insert(0, str(ROOT / "experiments"))
from zodiac import stats as S  # noqa: E402

T = ROOT / "transcriptions"
pytestmark = pytest.mark.skipif(not (T / "Z13.json").exists(), reason="transcriptions not built")


def load(name):
    return json.loads((T / name).read_text())


@pytest.mark.parametrize("c,n,classes", [
    ("Z13", 13, [[1, 12], [3, 11], [5, 7, 9], [8, 13]]),
    ("Z32", 32, [[1, 26], [2, 32], [6, 14]]),
])
def test_canonical(c, n, classes):
    doc = load(f"{c}.json")
    canon = [v for v in doc["variants"] if v["variant_id"] == f"{c}.canonical"][0]
    assert canon["length"] == n
    assert S.equality_classes(canon["glyph_ids"]) == classes
    assert doc["published_comparison"]["canonical_matches_published_exactly"]


@pytest.mark.parametrize("c", ["Z13", "Z32"])
def test_variants_well_formed(c):
    doc = load(f"{c}.json")
    db = load("symbols.json")["glyphs"]
    ids = [v["variant_id"] for v in doc["variants"]]
    assert len(ids) == len(set(ids)) == 4
    for v in doc["variants"]:
        assert len(v["glyph_ids"]) == len(v["source_positions_1based"]) == v["length"]
        assert all(g in db for g in v["glyph_ids"])
        assert v["justification"] and all(isinstance(j, str) and j for j in v["justification"])
        assert v["source_positions_1based"] == sorted(v["source_positions_1based"])


def test_apply_ops():
    from phase1_build_transcriptions import apply
    seq, pm = ["a", "b", "a", "c"], [1, 2, 3, 4]
    assert apply(seq, pm, {"op": "delete", "positions": [2]}) == (["a", "a", "c"], [1, 3, 4])
    assert apply(seq, pm, {"op": "merge", "positions": [4], "into": "a"})[0] == ["a", "b", "a", "a"]
    assert apply(seq, pm, {"op": "split", "positions": [1, 3], "new_ids": ["x", "y"]})[0] == ["x", "b", "y", "c"]


def test_controls_present():
    for c in ["Z408", "Z340"]:
        assert load(f"{c}.json")["variants"]
