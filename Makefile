PY := .venv/bin/python
# Base interpreter for the venv: Python 3.12 or newer. Override with `make setup BASE_PY=/path/to/python3.x`.
# Default: Homebrew python3.13 (`brew install python@3.13`). If uv is installed it is used instead.
BASE_PY ?= $(firstword $(wildcard /opt/homebrew/bin/python3.13 /usr/local/bin/python3.13) python3.13)
UV := $(shell command -v uv 2>/dev/null)

.PHONY: setup test env phase0 report check-python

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
