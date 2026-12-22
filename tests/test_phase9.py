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
