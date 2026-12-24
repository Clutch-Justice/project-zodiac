"""Review finding R-13: tests for control generation, the Phase 5 decision logic, the Phase 6 tests and the Phase 7
audit functions. The decision-logic tests recompute the reported Phase 5 outcomes from the stored result files with a
separate implementation, so they check the numbers in the claims ledger, not only the code paths."""
from __future__ import annotations

import collections
import csv
import importlib.util
import json
from pathlib import Path

import numpy as np
import pytest

from zodiac import phase5 as P

ROOT = Path(__file__).resolve().parents[1]


def _load(name):
    spec = importlib.util.spec_from_file_location(name, ROOT / "experiments" / f"{name}.py")
    m = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(m)
    return m


def _result(path):
    return json.loads((ROOT / path).read_text())


# ------------------------------------------------------------------ control generation

SEQ = list("ABCADEFGBHIJ")          # N = 12, S = 10, two repeated symbols


def test_c1m_matches_length_and_distinct_count():
    rng = np.random.default_rng(1)
    ids = P.to_ids(SEQ)
    for _ in range(200):
        x = P.make_control(P.C1M, SEQ, [], rng, {})["ids"]
        assert len(x) == len(ids) and len(np.unique(x)) == int(ids.max()) + 1


def test_c2_is_a_permutation_of_the_target():
    rng = np.random.default_rng(2)
    ids = P.to_ids(SEQ)
    for _ in range(50):
        x = P.make_control("C2_profile", SEQ, [], rng, {})["ids"]
        assert sorted(x.tolist()) == sorted(ids.tolist())


def test_c1_uniform_stays_in_range():
    rng = np.random.default_rng(3)
    ids = P.to_ids(SEQ)
    x = P.make_control("C1_uniform", SEQ, [], rng, {})["ids"]
    assert len(x) == len(ids) and x.min() >= 0 and x.max() < int(ids.max()) + 1


def test_unknown_family_raises():
    with pytest.raises(ValueError):
        P.make_control("C9_nonsense", SEQ, [], np.random.default_rng(0), {})


# ------------------------------------------------------------------ statistics

def test_empirical_and_leave_one_out_p():
    null = np.array([0.1, 0.5, 0.9, 1.3])
    assert P.empirical_p(1.0, null) == (1 + 1) / 5
    assert P.empirical_p(-5, null) == 1.0
    loo = P.loo_p(null, null, exclude_self=True)
    for i, v in enumerate(null):                       # same as the p of v against the null without itself
        rest = np.delete(null, i)
        assert loo[i] == pytest.approx((1 + np.sum(rest >= v)) / (len(rest) + 1))


def test_tmax_is_max_of_standardised_scores():
    ref = {"a": np.array([0.0, 1.0, 2.0]), "b": np.array([10.0, 12.0, 14.0])}
    t = P.tmax({"a": np.array([2.0]), "b": np.array([12.0])}, ref)
    assert t[0] == pytest.approx(max((2 - 1) / 1.0, (12 - 12) / 2.0))


# ------------------------------------------------------------------ Phase 5 decision, recomputed independently

ANALYSIS = "results/phase8/fixes/analysis_amendment3.json"


def _B(cipher, ledger_path=ROOT / "registers/trial_ledger.csv"):
    rows = [r for r in csv.DictReader(open(ledger_path))
            if r["cipher"] == cipher and r["counts_toward_denominator"] == "1"]
    return 1 + sum(not r["method"].startswith("prereg_primary_") for r in rows)


@pytest.mark.parametrize("cipher", ["Z13", "Z32"])
def test_phase5_decision_recomputed(cipher):
    a = _result(ANALYSIS)
    cfg, res = a["config"], a["result"]["ciphers"][cipher]
    targets = _result(cfg["targets_result"])["result"]["targets"]
    alpha = P.load_prereg()["decision"]["alpha"]
    assert res["B"] == _B(cipher)                       # denominator still current: no target rows added since
    fams = cfg["control_families"]
    all_pass, compat = True, True
    for vid, v in res["variants"].items():
        configs = list(v["target_s"])
        passes = {}
        for f in fams:
            ctl = _result(cfg["controls_results"][cipher][f])["result"]["variants"][vid]["s"]
            z_null = [(np.asarray(ctl[c], float) - np.mean(ctl[c])) / np.std(ctl[c], ddof=1) for c in configs]
            z_t = [(targets[f"{vid}|{c}"]["s"] - np.mean(ctl[c])) / np.std(ctl[c], ddof=1) for c in configs]
            T_null, T_t = np.max(np.stack(z_null), axis=0), max(z_t)
            p = (1 + np.sum(T_null >= T_t)) / (len(T_null) + 1)
            pc = min(1.0, res["B"] * p)
            stored = v["families"][f]
            assert stored["p"] == pytest.approx(p, rel=1e-12)
            assert stored["p_corrected"] == pytest.approx(pc, rel=1e-12)
            assert stored["pass"] == (pc < alpha)
            passes[f] = pc < alpha
        all_pass &= all(passes.values())
        compat &= passes[fams[0]] and passes["C2_profile"]
    assert res["statistically_promising"] == (all_pass and not cfg["discretionary_exceptions"])
    assert res["compatible_with_enciphered_language_all_variants"] == compat


def test_every_control_file_used_is_complete_and_clean():          # R-14 (status check), for the current analysis
    cfg = _result(ANALYSIS)["config"]
    for cipher, fams in cfg["controls_results"].items():
        for f, path in fams.items():
            m = _result(path)["meta"]
            assert m["status"] == "complete" and not m["git"]["dirty"], path


# ------------------------------------------------------------------ Phase 6

def test_phase6_decipher_segments_and_null_keys():
    m = _load("phase6_key_reuse")
    letters = m.decipher(["x", "y", "q", "x"], {"x": "A", "y": "B"})
    assert letters == ["A", "B", None, "A"]
    assert m.segments(letters) == ["AB", "A"]
    key = {"x": "A", "y": "B", "z": "B"}
    for k in m.permuted_keys(key, np.random.default_rng(0), 20):
        assert set(k) == set(key) and sorted(k.values()) == sorted(key.values())


def test_phase6_reported_correction_is_bonferroni_over_listed_tests():
    r = _result("results/phase6/key_reuse.json")["result"]["E1_key_reuse"]["results"]
    n = len(r)
    for v in r.values():
        assert v["p_score_bonferroni_within_E1"] == pytest.approx(min(1.0, v["p_score"] * n))


# ------------------------------------------------------------------ Phase 7

def test_phase7_conflicts_classes_fits():
    m = _load("phase7_audit")
    seq = ["g1", "g2", "g1", "g3"]
    assert m.conflicts(list("ABAC"), seq) == (0, 0)
    assert m.conflicts(list("ABCD"), seq) == (1, 1)    # repeated glyph read as two letters
    assert m.conflicts(list("ABAB"), seq) == (0, 1)    # homophonic fine; simple substitution conflict
    cls = m.classes(seq)
    assert cls.tolist() == [0, 1, 0, 2]
    assert m.fits("ABAC", cls, mono=True) and not m.fits("ABAB", cls, mono=True) and m.fits("ABAB", cls, mono=False)


def test_phase7_window_alternatives_counts_fits():
    m = _load("phase7_audit")
    cls = m.classes(list("abca"))                      # pattern X Y Z X
    out = m.window_alternatives("THATTHAT", cls, mono=True, cap=100)
    assert out["windows_tested"] == 5 and out["fitting_windows"] == 2   # THAT (twice); HATT, ATTH, TTHA fail


def test_phase7_counts_match_per_claim_classifications():
    a = _result("results/phase7/audit.json")["result"]
    c = collections.Counter(v["classification"] for v in a["claims"].values())
    for k, n in a["counts"].items():
        assert c.get(k, 0) == n


# ---- second review, finding F-12: a pass case, and completeness of the analysis over the frozen variants ----

def test_decision_primitives_pass_on_a_synthetic_signal_when_attainable():
    rng = np.random.default_rng(0)
    n = 16000
    ref = {"a": rng.normal(size=n), "b": rng.normal(size=n)}
    null = P.tmax(ref, ref)
    target = {"a": np.array([50.0]), "b": np.array([0.0])}          # far above every control replicate
    p = P.empirical_p(float(P.tmax(target, ref)[0]), null)
    assert p == 1 / (n + 1)
    alpha = 0.001
    assert min(1.0, 15 * p) < alpha            # attainable at a multiplicity of 15: the rule can say yes
    assert not min(1.0, 27 * p) < alpha        # at 27 the smallest possible corrected p is already above alpha


def test_current_analysis_covers_every_frozen_variant_and_family():
    full = _result(ANALYSIS)
    a, fams = full["result"], full["config"]["control_families"]
    pr = P.load_prereg()
    for cipher in ("Z13", "Z32"):
        spec = pr["targets"][cipher]
        got = a["ciphers"][cipher]["variants"]
        assert sorted(got) == sorted(spec["variants"])
        for v in got.values():
            assert sorted(v["families"]) == sorted(fams)
