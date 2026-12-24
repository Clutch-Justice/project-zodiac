PY := .venv/bin/python
# Base interpreter for the venv: Python 3.12 or newer. Override with `make setup BASE_PY=/path/to/python3.x`.
# Default: Homebrew python3.13 (`brew install python@3.13`). If uv is installed it is used instead.
BASE_PY ?= $(firstword $(wildcard /opt/homebrew/bin/python3.13 /usr/local/bin/python3.13) python3.13)
UV := $(shell command -v uv 2>/dev/null)

.PHONY: setup test env phase0 phase1 phase2 phase3 phase4 report check-python

setup:
	rm -rf .venv
ifneq ($(UV),)
	uv venv --python 3.13 .venv
	uv pip install --python $(PY) -r requirements.txt
else
	$(BASE_PY) -m venv .venv
	$(PY) -m pip install --upgrade pip
	$(PY) -m pip install -r requirements.txt
endif
	$(MAKE) check-python

check-python:
	@$(PY) -c "import sys; assert sys.version_info >= (3, 12), f'need Python >= 3.12, got {sys.version}'; print('Python', sys.version.split()[0], 'OK')"

test: check-python
	$(PY) -m pytest -q tests

env:
	$(PY) experiments/env_record.py --seed 0 --config configs/phase0/env_record.yaml

# Phase 0: audit of the prior AI package (requires sources/prior_ai/, which is git-ignored).
phase0: test env
	$(PY) experiments/phase0_prior_rerun.py --seed 0 --config configs/phase0/prior_rerun.yaml
	$(PY) experiments/phase0_independent_checks.py --seed 20261211 --config configs/phase0/independent_checks.yaml
	$(PY) experiments/phase0_env_migration_diff.py --seed 0 --config configs/phase0/env_migration_diff.yaml
	$(PY) experiments/phase0_report.py --seed 0 --config configs/phase0/report.yaml

report:
	$(PY) experiments/phase0_env_migration_diff.py --seed 0 --config configs/phase0/env_migration_diff.yaml
	$(PY) experiments/phase0_report.py --seed 0 --config configs/phase0/report.yaml

# Phase 1: sources manifest, glyph measurement, control verification, symbol DB and frozen variants.
phase1: test
	$(PY) experiments/phase1_sources_manifest.py --seed 0 --config configs/phase1/sources_manifest.yaml
	$(PY) experiments/phase1_glyph_extract.py --seed 0 --config configs/phase1/glyph_extract.yaml
	$(PY) experiments/phase1_control_verify.py --seed 0 --config configs/phase1/control_verify.yaml
	$(PY) experiments/phase1_build_transcriptions.py --seed 0 --config configs/phase1/symbols.yaml
	$(PY) experiments/phase1_report.py --seed 0 --config configs/phase1/report.yaml

# Phase 2: positive controls (requires git-ignored corpora/brown_raw/brown.zip and the published files).
phase2: test
	$(PY) experiments/phase2_corpus_lm.py --seed 20261211 --config configs/phase2/corpus_lm.yaml
	$(PY) experiments/phase2_reproduce.py --seed 0 --config configs/phase2/reproduce.yaml
	$(PY) experiments/phase2_habits.py --seed 20261212 --config configs/phase2/habits.yaml
	$(PY) experiments/phase2_solver_calibration.py --seed 20261213 --config configs/phase2/solver_calibration.yaml
	$(PY) experiments/phase2_blind_windows.py --seed 20261214 --config configs/phase2/blind_windows.yaml
	$(PY) experiments/phase2_report.py --seed 0 --config configs/phase2/report.yaml

# Phase 3: information-theoretic limits (requires Phase 2 results and corpora/brown_raw/brown.zip).
phase3: test
	$(PY) experiments/phase3_limits.py --seed 20261219 --config configs/phase3/limits.yaml
	$(PY) experiments/phase3_report.py --seed 0 --config configs/phase3/report.yaml

# Phase 4: design feasibility checks behind the preregistration (controls only; no target data).
phase4: test
	$(PY) experiments/phase4_feasibility.py --seed 2026122001 --config configs/phase4/feasibility.yaml

# Phase 5: controls run on GitHub Actions (push run/phase5-gate, then run/phase5-controls; results come back on
# results/phase5-* branches). Targets run locally only (they refuse to run on CI). Order fixed by PREREGISTRATION.md.
phase5-local: test
	$(PY) experiments/phase5_targets.py --seed 2026122120 --config configs/phase5/targets.yaml
	$(PY) experiments/phase5_admissibility.py --seed 2026122140 --config configs/phase5/admissibility_targets.yaml
	$(PY) experiments/phase5_structural.py --seed 2026122130 --config configs/phase5/structural.yaml
	$(PY) experiments/phase5_analysis.py --seed 0 --config configs/phase5/analysis.yaml
	$(PY) experiments/phase5_report.py --seed 0 --config configs/phase5/report.yaml

phase6: test
	$(PY) experiments/phase6_key_reuse.py --seed 2026122201 --config configs/phase6/key_reuse.yaml
	$(PY) experiments/phase6_manuals.py --seed 0 --config configs/phase6/manuals.yaml
	$(PY) experiments/phase6_report.py --seed 0 --config configs/phase6/report.yaml

phase7: test
	$(PY) experiments/phase7_audit.py --seed 0 --config configs/phase7/audit.yaml
	$(PY) experiments/phase7_report.py --seed 0 --config configs/phase7/report.yaml

phase8-claims:
	$(PY) experiments/phase8_claims.py --seed 0 --config configs/phase8/claims.yaml

phase8-compare:
	$(PY) experiments/phase5_analysis.py --seed 0 --config configs/phase8/analysis_repcontrols.yaml
	$(PY) experiments/phase8_compare.py --seed 0 --config configs/phase8/compare.yaml

phase8-fixes:
	$(PY) experiments/phase5_analysis.py --seed 0 --config configs/phase8/fixes/analysis_current_ledger.yaml
	$(PY) experiments/phase5_analysis.py --seed 0 --config configs/phase8/fixes/analysis_amendment3.yaml
	$(PY) experiments/phase5_analysis.py --seed 0 --config configs/phase8/fixes/analysis_amendment3_phase5ledger.yaml

phase8-fixes-report:
	$(PY) experiments/phase8_fixes_report.py --seed 0 --config configs/phase8/fixes/report.yaml

# Phase 9: final reports and classifications (configs/phase9/protocol.yaml), then checks on the outputs.
# Amendment 4 reporting from the merged power-gate result (the gate itself runs on GitHub Actions).
amend4-report:
	$(PY) experiments/amend4_power_intervals.py --seed 0 --config configs/amendment4/power_intervals.yaml
	$(PY) experiments/amend4_report.py --seed 0 --config configs/amendment4/report.yaml

# Phase 9: recomputations for the second review, then the reports and their checks (no solver runs).
phase9: test
	$(PY) experiments/phase9_review2_checks.py --seed 0 --config configs/phase9/review2_checks.yaml
	$(PY) experiments/phase9_corrections.py --seed 0 --config configs/phase9/corrections.yaml
	$(PY) experiments/phase9_r14_reproduce.py --seed 0 --config configs/phase9/r14_reproduce.yaml
	$(PY) experiments/phase9_report.py --seed 0 --config configs/phase9/report.yaml
	$(PY) experiments/phase9_checks.py --seed 0 --config configs/phase9/checks.yaml
