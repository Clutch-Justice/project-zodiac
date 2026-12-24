from zodiac import phase9 as P


def test_resolve_wildcards_prefix_and_index():
    d = {"Z13.a": {"x": [1, 2]}, "Z13.b": {"x": [3, 4]}, "Z32.a": {"x": [5, 6]}}
    assert P.resolve(d, ["~Z13", "x", 1]) == [2, 4]
    assert sorted(P.resolve(d, ["*", "x", 0])) == [1, 3, 5]
    assert P.resolve(d, ["missing"]) == []


def test_reduce_and_format():
    assert P.reduce_vals([3, 1, 2], "min") == 1
    assert P.reduce_vals(["a", "b", "a"], "count") == {"a": 2, "b": 1}
    assert P.reduce_vals([[1, 2, 3]], "len") == 3
    assert P.fmt(0.0015, "pct") == "0.15%"
    assert P.fmt(0.995, "pct") == "99.5%"
    assert P.fmt(0.0043, "g3") == "0.0043"
    assert P.fmt(False, "yesno") == "no"


def _claims(sp, compat, falsified=False, readings=5):
    C = {}
    for k, v in {"P5-1": sp, "P5-2": sp, "P5-9": compat, "P5-10": compat, "P5-13": falsified, "P5-14": falsified,
                 "P5-16": readings, "P5-18": readings}.items():
        C[k] = {"value": v}
    return C


def test_classify_levels():
    assert P.classify(_claims(False, False), {})["Z13"]["classification"] == "INSUFFICIENT EVIDENCE"
    assert P.classify(_claims(False, True), {})["Z32"]["classification"] == "COMPATIBLE BUT NONUNIQUE"
    assert P.classify(_claims(True, True), {})["Z13"]["classification"] == "STATISTICALLY PROMISING"
    assert P.classify(_claims(False, True, readings=1), {})["Z13"]["classification"] == "INSUFFICIENT EVIDENCE"


def test_weak_reading_sensitivity():
    r = P.classify(_claims(False, False), {})["Z13"]
    assert r["sensitivity_weak_compatibility_reading"] == "COMPATIBLE BUT NONUNIQUE"
    r = P.classify(_claims(False, False, falsified=True), {})["Z13"]
    assert r["sensitivity_weak_compatibility_reading"] == "INSUFFICIENT EVIDENCE"


# ---- second review, finding F-07: the output checks must catch what the protocol says they catch ----

import importlib.util
import re
from pathlib import Path

_spec = importlib.util.spec_from_file_location(
    "phase9_checks", Path(__file__).resolve().parents[1] / "experiments" / "phase9_checks.py")
K = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(K)


def _loc(text):
    return any(re.search(p, text, re.I) for p in K.LOCATION)


def test_location_patterns_catch_units_with_numbers_and_number_words():
    for bad in ["about 6 inches along", "three radians from", "a bearing of", "12 degrees", "2.5 miles", "its coordinates"]:
        assert _loc(bad), bad
    assert not _loc('A later letter mentions inches and "Radians". We tested whether')


def test_forbidden_word_exemption_is_case_sensitive():
    f = lambda t: [m.group(0) for m in K.FORBIDDEN.finditer(K.FORBIDDEN_OK.sub(" ", t))]  # noqa: E731
    assert f("the level DEMONSTRABLY SOLVED and the unsolved ciphers") == []
    assert f("the cipher is demonstrably solved") == ["solved"]
    assert f("we cracked it") == ["cracked"]


def test_private_run_matching_is_by_substring_and_case_folded():
    g = K.grams({"ABCDEFGHIJKL"}, 8)
    L = K.letters("Lower case: cdef-ghij kl and more")
    assert any(L[i:i + 8] in g for i in range(len(L) - 7))
    assert not any(K.letters("nothing here")[i:i + 8] in g for i in range(5))


def test_label_units_flag_unlabelled_text():
    text = "## A\n\n**OBSERVATION.** Lead-in:\n\n- item one\n- item two\n\nBare paragraph.\n\n## B\n\n- orphan item\n"
    kinds = [(k, bool(K.LABELS.search(b))) for k, b, _ in K.units(text)]
    assert kinds == [("para", True), ("item", False), ("item", False), ("para", False), ("item", False)]
