# STATE

**Current phase:** Phase 0 complete; awaiting principal investigator review. Phase 1 not started.
**Last updated:** 2026-12-10
**Preregistration:** not yet written (Phase 4).

## Phase 0: done
- Repository built: `src/zodiac/` (run harness, append-only ledger, structural statistics), `experiments/`, `configs/phase0/`, `tests/` (27 tests, `make test`), `Makefile`, pinned `requirements.txt`.
- Environment recorded in `results/environment.json`. Follow-up (2026-12-10): migrated from the end-of-life macOS system CPython 3.9.6 to Homebrew CPython 3.13.18 in `.venv/` (`make setup`; uv used if installed). Pins in `requirements.txt` are limited to releases at least 14 days old. All Phase 0 work re-run; comparison in report section 8 (`results/phase0/env_migration_diff.json`).
- Every experiment takes `--seed` and `--config` and writes JSON with config hash, seed, git commit + dirty flag, start/end time, wall-clock duration and budget status.
- Prior AI package (`sources/prior_ai/Research/`, OpenAI GPT, 2026-12-10, UNVERIFIED) audited. Report: `reports/prior_ai_audit.md` (generated from `results/phase0/`).

## Phase 0: findings (see report for numbers)
- OBSERVATION: the prior script re-runs unmodified and reproduces its shipped outputs (integer counts identical; 5 float fields differ in the last digit).
- OBSERVATION: an independent re-implementation found no numeric discrepancies in the equality pattern, combinatorial counts, window profiles, simulation ratios, homophone controls or held-out test.
- CONCLUSION: the prior arithmetic is reproducible; its inputs are unsourced and several statistics are uninformative (the "conditional pattern probability"; the held-out "recovery" test measures key coverage only). No prior numbers are imported.
- The prior package ran 13 distinct configurations against Z13 before preregistration (dictionary search; reuse of the Z408/Z340 keys). Ledger: 39 rows (13 original external runs, 13 audit re-runs under Python 3.9, 13 under Python 3.13), all kept for traceability. New column `counts_toward_denominator` counts each configuration once: **multiple-comparison denominator = 13**.
- Harness fixes during follow-up: the git "dirty" flag was wrongly set by run outputs (registers/, then results/ and reports/); now excluded. One Python 3.13 run whose outputs carried the wrong flag was discarded (outputs and its ledger rows reverted) and re-run from clean commit e498684. The ledger migration result (`results/phase0/ledger_migrate_denominator.json`) was produced before its code was committed and is honestly marked dirty.
- Three AI-derived hypotheses logged (H-001..H-003). Five source gaps logged (G-001..G-005).

## Not done / limitations
- No solver or scorer exists yet; their unit tests come with them (Phase 2).
- Transcriptions in Phase 0 are the prior AI's, checked only against low-resolution redraws. Not adopted.
- Source images in `sources/` are untracked in git pending a rights decision by the PI.

## Next
- Phase 1 (evidence and transcriptions), when the PI approves. Needs better source images (G-001, G-002).

## Phase 1 task list (queued, not started)
- **P1-T01 Verify Z408 and Z340 ciphertexts and keys against named publications (source gap G-003).** Retrieve the Oranchak, Blake and Van Eycke paper (arXiv:2403.17350, 2024) and David Oranchak's published Z408/Z340 transcriptions; record URL, retrieval date and sha256 in `sources/SOURCES.md`. Build our own machine-readable Z408/Z340 transcriptions and keys from those sources, then diff them glyph by glyph against the prior AI package's versions and log every difference. Phase 2 may not use any key that has not passed this check.
- P1-T02 Build `sources/SOURCES.md` and the symbol database (CLAUDE.md, Phase 1).
- P1-T03 Produce Z13 and Z32 transcription variants with image-based justifications; freeze at end of Phase 1.

## Reproduce Phase 0
`make setup && make phase0` (requires the git-ignored `sources/prior_ai/` folder).
