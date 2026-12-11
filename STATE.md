# STATE

**Current phase:** Phase 0 complete; awaiting principal investigator review. Phase 1 not started.
**Last updated:** 2026-12-10
**Preregistration:** not yet written (Phase 4).

## Phase 0: done
- Repository built: `src/zodiac/` (run harness, append-only ledger, structural statistics), `experiments/`, `configs/phase0/`, `tests/` (27 tests, `make test`), `Makefile`, pinned `requirements.txt`.
- Environment recorded in `results/environment.json` (CPython 3.9.6 system interpreter, numpy 2.0.2, macOS 15.3.1 arm64). Note: CPython 3.9 is end-of-life; migrating later requires re-running everything.
- Every experiment takes `--seed` and `--config` and writes JSON with config hash, seed, git commit + dirty flag, start/end time, wall-clock duration and budget status.
- Prior AI package (`sources/prior_ai/Research/`, OpenAI GPT, 2026-12-10, UNVERIFIED) audited. Report: `reports/prior_ai_audit.md` (generated from `results/phase0/`).

## Phase 0: findings (see report for numbers)
- OBSERVATION: the prior script re-runs unmodified and reproduces its shipped outputs (integer counts identical; 5 float fields differ in the last digit).
- OBSERVATION: an independent re-implementation found no numeric discrepancies in the equality pattern, combinatorial counts, window profiles, simulation ratios, homophone controls or held-out test.
- CONCLUSION: the prior arithmetic is reproducible; its inputs are unsourced and several statistics are uninformative (the "conditional pattern probability"; the held-out "recovery" test measures key coverage only). No prior numbers are imported.
- The prior package ran 13 distinct configurations against Z13 before preregistration (dictionary search; reuse of the Z408/Z340 keys). Logged in the trial ledger (26 rows: original + audit re-run, same parameter hashes). These count toward the multiple-comparison denominator.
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
