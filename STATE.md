# STATE

**Current phase:** Phase 5 IN PROGRESS, paused for a principal investigator decision (solver gate failed; amendment needed). No target has been run.
**Last updated:** 2026-12-20 (Phase 5 paused at the solver gate)
**Preregistration:** LOCKED at commit `b4ce446839ad8dae52c9eba72d8610129d70b806` (`PREREGISTRATION.md`; frozen parameters `configs/prereg/phase5.yaml`, sha256 `37fc3689158f1ec8ff95adbc108407235b277f874259be01913de86b21d63e13`). Amendments only by dated entry in its section 13.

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

## Phase 2: done (report: `reports/phase2_positive_controls.md`, generated from `results/phase2/`)
- Primary language model: letter 5-gram (Witten-Bell) on the Brown Corpus (1961), chosen by held-out cross-entropy among orders 3-5. Corpus kept local (non-commercial licence); provenance `corpora/PROVENANCE_brown.md`; model rebuilt by `experiments/phase2_corpus_lm.py` (git-ignored, hash recorded).
- Published decryptions reproduced end to end (`results/phase2/reproduce.json`). Z340 transposition implemented from the paper's text: (1,2)-decimation of rows 1-9 and 10-18 plus the two stated corrections; rows 19-20 matched by recovering reversed segments from the published text (not derived).
- Construction habits measured (`results/phase2/habits.json`): homophone counts, cycling, repeat avoidance, key conflicts, filler, transposition structure. New exploratory hypothesis H-004.
- Solver (annealed Gibbs homophonic solver) calibrated on held-out English only (`results/phase2/solver_calibration.json`).
- BLIND test on every 13- and 32-symbol window of Z408 and Z340 (`results/phase2/blind_windows.json`): no exact recoveries; the solver's best answer scored at least as well as the truth in almost every window (a limit of the text and score, not of the search); no window met the confidence rule.
- Full-length blind solves of Z408 / Z340 did NOT reach the truth's score (search failure at full length). The solver must be strengthened before it is used as evidence at full length.
- Blind-window run exceeded its budget (3404 s vs 1800 s; status incomplete_over_budget) because of memory pressure (7 workers, 8 GB). All windows were solved; reported as over budget, not partial. Future runs: size n_jobs to memory.
- No searches against Z13/Z32; trial ledger unchanged (denominator 13). Source gaps G-004, G-006 updated; G-007 (authenticated correspondence corpus for the author model) added.
- Author-specific model: not built (no corpus, G-007); not used.

### Carried forward
- P2-T00 (Z408 position 106) and P1-T04 (glyph identity across ciphers): open, need a Z408 image (G-006).
- Strengthen the full-length solver (more restarts/sweeps, or a cycling-aware model) if later phases rely on full-length recovery.

## Phase 3: done (report: `reports/phase3_information_limits.md`, generated from `results/phase3/limits.json`)
- Classical unicity distance U = H(K)/D (Shannon 1949) for simple, homophonic, Vigenere-family and columnar+substitution families, at Shannon 1951 long-context entropy and at measured model entropies.
- Pattern-specific expected number of meaningful decryptions (random-cipher model, exact compatible-plaintext counts, letter-coincidence refinement) for every frozen Z13/Z32 variant and ten families, plus transposition add-ons and larger plaintext alphabets for Z32.
- Entropy inputs: Shannon 1951 (0.6-1.3 bits, out of domain for short fragments), measured Brown conditional entropies, a context-aware lower bound (added after the first run; disclosed; original verdicts kept), and model cross-entropy of fragments (upper bound).
- CONCLUSIONS: Z32 not unique under every family, variant and alphabet at the context-aware bound; simple substitution of a 26-letter plaintext impossible. Z13 canonical/crosshair-null under simple or homophonic substitution sits at the edge (crossover about 1.5-1.7 bits/letter vs context-aware bound 1.48-1.55); every other Z13 reading or family is not unique.
- Validation: estimate predicts non-unique for every 13/32-symbol control window and unique for the full Z408/Z340 texts, matching Phase 2.
- No candidate plaintexts generated; trial ledger unchanged (denominator 13). H-002 updated, H-005 added; source gap G-008 added.

## Phase 4: done (`PREREGISTRATION.md`, locked at `b4ce446`)
- Confirmatory set: Z13 x {monoalphabetic, homophonic, periodic p=2, p=3}; Z32 x {homophonic, periodic p=2, p=3}; all 8 frozen variants; Brown-only scoring with the Phase 2 5-gram model; annealed Gibbs solver (3 restarts, 40 sweeps; injective mask for injective families).
- Decision rule: max-T over configurations per variant, Bonferroni over other counted ledger rows (Z13 B=15, Z32 B=2), corrected p < 0.001 against every control family (C1 uniform, C2 profile permutation, C3 English enciphered, C4 Zodiac windows) for every variant, with no discretionary exceptions. 16,000 (Z13) / 10,000 (Z32) replicates per family.
- Stated in advance: a genuine but ordinary English plaintext is not expected to meet the rule (power note); a secondary compatibility test (vs C1/C2) and admissibility counts are reported but never decide.
- Structural tests S1 (H-001) and S2 (H-003) with falsification criteria; new hypotheses H-006 (Z13) and H-007 (Z32).
- Design feasibility (controls only): `results/phase4/feasibility.json`. Expected about 2 CPU-hours per control family; lowest C3 acceptance is Z32 periodic p=2 (about 5e-5 per draw), with a pilot stop rule.
- Target outputs go only to `private/phase5/`. No search against Z13 or Z32 has been run. Ledger unchanged (13 counted rows, all Z13).

## Phase 5: in progress (paused)
- Pipeline built (`src/zodiac/phase5.py`, `experiments/phase5_*.py`, `configs/phase5/`), tests pass.
- Preregistered solver gate FAILED: best >= truth in 0.57 of 200 monoalphabetic controls (threshold 0.90), `results/phase5/solver_gate.json`.
- Controls-only diagnostics (`results/phase5/amendment1_gate_diagnostic{,2,3}.json`): raising sweeps or temperature alone does not reach 0.90 for Z13; many restarts with the batched sampler do (30 restarts x 100 sweeps about 0.90-0.96; 100 x 100 about 0.93-0.98), but the full preregistered replicate counts then need days of CPU time. Diagnostic 2 ran from a working tree with an uncommitted (behaviour-neutral) amendment loader: `dirty: true`.
- No amendment written yet; awaiting PI choice of settings/scope. No target run, no ledger rows added.

## Next
- Phase 5 (confirmatory searches), when the PI approves. Order fixed by the preregistration: solver gate, pilot timing, all controls, then targets, structural tests, admissibility.

## Reproduce
`make setup && make phase0` (requires the git-ignored `sources/prior_ai/` folder), then `make phase1` (requires the git-ignored published files listed in `sources/SOURCES.md`), then `make phase2` (also requires `corpora/brown_raw/brown.zip`; see `corpora/PROVENANCE_brown.md`), then `make phase3`, then `make phase4`.
