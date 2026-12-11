# STATE

**Current phase:** Phase 1 complete; awaiting principal investigator review. Phase 2 not started.
**Last updated:** 2026-12-10 (Phase 1 finished 2026-12-11 UTC)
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

## Phase 1: done (report: `reports/phase1_evidence_transcriptions.md`)
- `sources/SOURCES.md` generated from `configs/phase1/sources_manifest.yaml` (hashes computed). Published Z408/Z340/Z13/Z32 machine-readable files and the arXiv paper retrieved by a background agent under suspect-blind instructions; the agent's reported hashes were re-checked. Files without redistribution rights (arXiv PDF, unlicensed key-visualizer repo) are git-ignored; GPL-3.0 AZdecrypt files are committed with a notice.
- Glyphs segmented and measured (`results/phase1/glyph_extract.json`, crops in `results/phase1/glyphs/`). Symbol database: `transcriptions/symbols.json`.
- **Variants FROZEN:** `transcriptions/Z13.json` and `transcriptions/Z32.json`, 4 variants each (canonical; circles_distinct / squares_merged; crosshair_null; both). File hashes in `results/phase1/build_transcriptions.json`. Any new variant needs a logged justification and counts as a new trial family.
- Canonical Z13/Z32 readings match the published AZdecrypt transcriptions exactly (non-blind check; see report section 6).
- Control ciphers: `transcriptions/Z408.json`, `transcriptions/Z340.json`. Z340 verified; Z408 has two unresolved source disagreements kept as variants.
- No searches against Z13/Z32; trial ledger unchanged (denominator still 13). No new hypotheses. Source gaps G-001 and G-003 updated, G-006 added.
- Harness fix: numpy scalar types (including bool) now serialise in result JSON. Pillow 13.0.0 added (14-day pin rule).

### Phase 1 task list (final status)
- P1-T01 Verify Z408/Z340 against named publications: **done** for Z340; Z408 has two documented disagreements (G-006).
- P1-T02 SOURCES.md and symbol database: **done**.
- P1-T03 Z13/Z32 variants with image-based justifications, frozen: **done**.
- P1-T04 Check that shared ASCII codes across ciphers are the same drawn glyph: **not done, carried to Phase 2** (needs glyph images, G-006).

## Next
- Phase 2 (positive controls on Z408/Z340), when the PI approves. First tasks: P2-T00 resolve or carry the Z408 position-106 reading using a Z408 image (G-006); P1-T04 glyph-shape check.
- A better Z13 source (G-001) would strengthen the circled-glyph variants; adding it later does not change the frozen variants unless a new variant is justified and logged.

## Reproduce
`make setup && make phase0` (requires the git-ignored `sources/prior_ai/` folder), then `make phase1` (requires the git-ignored published files listed in `sources/SOURCES.md`).
