import json
import sys
from argparse import Namespace
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))
from zodiac import ledger  # noqa: E402
from zodiac.runmeta import Run, config_hash  # noqa: E402


def test_config_hash_is_order_independent():
    assert config_hash({"a": 1, "b": [1, 2]}) == config_hash({"b": [1, 2], "a": 1})
    assert config_hash({"a": 1}) != config_hash({"a": 2})


def test_run_writes_required_metadata(tmp_path):
    out = tmp_path / "r.json"
    args = Namespace(seed=7, config=tmp_path / "c.yaml")
    with Run("t", args, {"x": 1}, out_path=out) as run:
        run.result["v"] = 3
    d = json.loads(out.read_text())
    for k in ["config_hash", "seed", "git", "start_utc", "end_utc", "wall_clock_seconds", "status"]:
        assert k in d["meta"]
    assert d["meta"]["seed"] == 7 and d["meta"]["status"] == "complete" and d["result"]["v"] == 3


def test_run_records_errors(tmp_path):
    out = tmp_path / "r.json"
    args = Namespace(seed=1, config=tmp_path / "c.yaml")
    with pytest.raises(ValueError):
        with Run("t", args, {}, out_path=out):
            raise ValueError("boom")
    assert json.loads(out.read_text())["meta"]["status"] == "error"


def test_run_flags_over_budget(tmp_path):
    out = tmp_path / "r.json"
    args = Namespace(seed=1, config=tmp_path / "c.yaml")
    with Run("t", args, {"budget_seconds": 0}, out_path=out):
        sum(range(10000))
    assert json.loads(out.read_text())["meta"]["status"] == "incomplete_over_budget"


def _row(i, cipher="Z13", ph="h1"):
    r = {k: f"{k}{i}" for k in ledger.FIELDS if k != "counts_toward_denominator"}
    r.update(cipher=cipher, parameters_hash=ph)
    return r


def _empty(tmp_path):
    p = tmp_path / "l.csv"
    p.write_text(",".join(ledger.FIELDS) + "\n")
    return p


def test_ledger_is_append_only(tmp_path):
    p = _empty(tmp_path)
    ledger.append([_row(1)], p)
    with pytest.raises(ValueError):
        ledger.append([_row(1)], p)
    with pytest.raises(ValueError):
        ledger.append([{"trial_id": "x"}], p)
    assert len(ledger.read_rows(p)) == 1


def test_identical_rerun_counted_once(tmp_path):
    p = _empty(tmp_path)
    ledger.append([_row(1, ph="a"), _row(2, ph="a"), _row(3, ph="b"), _row(4, cipher="Z32", ph="a")], p)
    ledger.append([_row(5, ph="a")], p)
    rows = ledger.read_rows(p)
    assert [r["counts_toward_denominator"] for r in rows] == ["1", "0", "1", "1", "0"]
    assert ledger.denominator(rows) == 3
    ledger.validate(rows)


def test_wrong_explicit_flag_rejected(tmp_path):
    p = _empty(tmp_path)
    ledger.append([_row(1, ph="a")], p)
    bad = _row(2, ph="a"); bad["counts_toward_denominator"] = "1"
    with pytest.raises(ValueError):
        ledger.append([bad], p)


def test_migration_adds_column_once(tmp_path):
    p = tmp_path / "l.csv"
    old = [f for f in ledger.FIELDS if f != "counts_toward_denominator"]
    lines = [",".join(old)] + [",".join(_row(i, ph=ph)[k] for k in old) for i, ph in [(1, "a"), (2, "a"), (3, "b")]]
    p.write_text("\n".join(lines) + "\n")
    assert ledger.add_denominator_column(p) == 3
    rows = ledger.read_rows(p)
    assert [r["counts_toward_denominator"] for r in rows] == ["1", "0", "1"]
    with pytest.raises(ValueError):
        ledger.add_denominator_column(p)


def test_ledger_replication_suffix(tmp_path, monkeypatch):
    """Phase 8: a re-run of an existing configuration gets a distinct trial_id and counts 0."""
    from zodiac import ledger
    path = tmp_path / "ledger.csv"
    path.write_text(",".join(ledger.FIELDS) + "\n")
    row = {k: "x" for k in ledger.FIELDS if k != "counts_toward_denominator"}
    row.update(trial_id="T1", cipher="Z13", parameters_hash="h", status="complete")
    ledger.append([row], path)
    import pytest
    with pytest.raises(ValueError):
        ledger.append([row], path)
    monkeypatch.setenv("ZODIAC_TRIAL_ID_SUFFIX", "-P8R")
    ledger.append([row], path)
    rows = ledger.read_rows(path)
    assert [r["trial_id"] for r in rows] == ["T1", "T1-P8R"]
    assert [r["counts_toward_denominator"] for r in rows] == ["1", "0"]
