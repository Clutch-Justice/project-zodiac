PY := .venv/bin/python
SYS_PY ?= /usr/bin/python3

.PHONY: setup test env phase0 report clean-phase0

setup:
	$(SYS_PY) -m venv .venv
	$(PY) -m pip install --upgrade pip
	$(PY) -m pip install -r requirements.txt

test:
	$(PY) -m pytest -q tests

env:
	$(PY) experiments/env_record.py --seed 0 --config configs/phase0/env_record.yaml

# Phase 0: audit of the prior AI package (requires sources/prior_ai/, which is git-ignored).
phase0: test env
	$(PY) experiments/phase0_prior_rerun.py --seed 0 --config configs/phase0/prior_rerun.yaml
	$(PY) experiments/phase0_independent_checks.py --seed 20261211 --config configs/phase0/independent_checks.yaml
	$(PY) experiments/phase0_report.py --seed 0 --config configs/phase0/report.yaml

report:
	$(PY) experiments/phase0_report.py --seed 0 --config configs/phase0/report.yaml
