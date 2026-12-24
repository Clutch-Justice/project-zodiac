# STATE

**Current phase:** Phase 9 DONE. All phases complete; stopped for the principal investigator.
**Last updated:** 2026-12-24 (second adversarial review of the Phase 9 outputs; corrections applied; two items open for the PI)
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

## Phase 5: done (report `reports/phase5_confirmatory.md`, generated from `results/phase5/`)
- Preregistered solver gate FAILED (0.57 vs 0.90, `results/phase5/solver_gate.json`); controls-only diagnostics; then two dated amendments before any target run (PREREGISTRATION.md section 13):
  - Amendment 1 (`configs/prereg/phase5_amendment1.yaml`): 100 restarts x 100 sweeps, tau_start 0.5, batched sampler; float32-rounded model (byte-identical on macOS and Linux); gate on all 7 configurations; controls on GitHub Actions, targets local only.
  - Amendment 2 (`configs/prereg/phase5_amendment2.yaml`): Z32 per-family control budget 80 -> 110 CPU-h after the pilot projected 82.3; pilot-sized 68-job matrix.
- Amended gate passed, 7/7 configurations 0.93-1.00 (`results/phase5/solver_gate_amendment1.json`, Actions run 50654535102). Mac vs Linux: 16 control replicates bit-identical (`results/phase5/repro_local/`, `results/phase5/repro_actions/`).
- Controls: 8 families complete, 16,000 (Z13) / 10,000 (Z32) replicates per variant, about 350 runner CPU-hours, all within budget (`results/phase5/controls_*.json`, Actions run 50658538600, commit 26f8ed6).
- Targets, target admissibility, S1/S2 run locally at commit 8d8b0ab; target strings only in `private/phase5/` (git-ignored), not screened or released.
- OBSERVATION: decision rule NOT met for Z13 or Z32 (smallest corrected p: Z13 0.208, Z32 0.009; threshold 0.001). Compatibility test (vs C1/C2) not passed for any variant of either cipher. Controls often produce "meaningful-looking" output.
- OBSERVATION: S1 does not falsify H-001 (Z13's repeats unlikely under Z408-style strict rotation, p 0.0006 canonical). S2 does not falsify H-003 (Z32's 3 repeated pairs typical under rotated homophones).
- Ledger: 30 Phase 5 rows (28 target configurations + S1 + S2); counted rows Z13 18, Z32 4 (variants of one configuration share a parameters hash).

## Phase 6: done (report `reports/phase6_exploratory.md`, generated from `results/phase6/`). Everything EXPLORATORY.
- E1 key reuse (`results/phase6/key_reuse.json`): Z13/Z32 deciphered with the published Z408 and Z340 keys (glyphs matched by AZdecrypt code). No reuse indicated (16 tests, smallest p 0.0086, 0.138 after x16). The test has power for direct Z408-key reuse, little for the transposed Z340 key. 16 ledger rows (P6-E1-*); target strings only in `private/phase6/`.
- E2: Latin-letter glyphs stand for themselves at chance rate in both published keys.
- E3: mirrored and open/filled pairs map to different letters, except the filled and part-filled squares (same letter in both keys; pair list not blind) -> H-008.
- E4: Z13 and Z32 share 5 glyph types; the anchor-like glyph is absent from Z408/Z340 -> H-009.
- E5: Gaines 1939 full text (Project Gutenberg #75074) measured (`results/phase6/manuals.json`); other pre-1970 manuals bibliographic only (G-009).
- Candidate amendments A-1 to A-4 listed in the report; none run.

## Phase 7: done (report `reports/phase7_prior_claims.md`, register `registers/prior_claims.csv`, both generated)
- Audit rules fixed and committed before any claim was collected (`configs/phase7/protocol.yaml`, commit a125d6c).
- 8 claims accepted from 7 logged searches (`configs/phase7/search_log.yaml`); a sample, not a census (G-010). Source pages saved and hashed under `sources/prior_claims/` (git-ignored). Location-specific Z32 plaintexts only in `private/phase7/`.
- OBSERVATION (`results/phase7/audit.json`): INVALID 7, VALID_BUT_NONUNIQUE 1, POTENTIALLY_CORROBORATED 0. Every scorable claim scores below a reading the solver finds for the same cipher. 8 ledger rows (P7-PC-*).
- Z13 canonical admits no held-out running-text or name fit as a substitution; the circles-split variant admits about a hundred; Z32 homophonic about a hundred in 389k windows.

## Phase 8: done (report `reports/phase8_review_replication.md`, generated)
- Protocol committed before either agent ran (`configs/phase8/protocol.yaml`, commit 007e97c), plus one dated note after replication attempt 1 (setup flaws: duplicate trial IDs, transcription rebuild dirtying the checkout).
- Adversarial review (separate agent, no narrative): 15 findings, all CONFIRMED by `experiments/phase8_review_checks.py`; plus P8-REP-01 from replication. Logged in `registers/review_findings.csv`. Main points: the Phase 5 rule and the secondary test almost never pass for genuine enciphered English at these lengths, and the rule is now unattainable at the current denominator; C1 control not matched in repeat structure; ledger undercounts (variant missing from parameters_hash; admissibility target runs unlogged); Phase 3 uniqueness counts lean on a rule added after the first run.
- Replication (fresh clone locally + GitHub Actions run 50717929956, seeds + 1000003): 38 results compared, 0 decision changes, 0 divergent KS (112) or proportion (19) tests; 4 of 15 deterministic results differ, all explained (stale environment record; seed-dependent inputs; ledger bookkeeping; embedded build metadata). Smallest Z32 corrected p moves 0.0086 -> 0.040-0.045 with the solver seed.
- Replication ledger rows: 67, phase 8, suffix -P8R, none counted.

## Phase 9: done (generated by `make phase9`; protocol `configs/phase9/protocol.yaml`, written after all results were known and disclosed as such)
- Outputs: `reports/technical_report.md`, `reports/public_summary.md` (under the word limit; count in `results/phase9/checks.json`), `reports/claims_ledger.csv` (every number in both reports, with result file, JSON path, producing experiment and commit), `results/phase9/classification.json`.
- Classification (CONCLUSION): Z13 INSUFFICIENT EVIDENCE; Z32 INSUFFICIENT EVIDENCE. Neither passes the preregistered compatibility test, which has almost no power at these lengths. Sensitivity: under a weaker 'no structural contradiction' reading both would be COMPATIBLE BUT NONUNIQUE, a reading matched random sequences also meet.
- Checks passed (`results/phase9/checks.json`): every number traceable to a claim; no private or claimed plaintext; no location-like pattern; no claimant name in the public summary; forbidden words absent.
- Rubric (CLAUDE.md section 5) not applied: one conflict-free candidate, so no ranking; stated in the report.
- R-13 FIXED and R-14 LOGGED 2026-12-22 (PI rule: fix only if it affects a reported statement). R-13 affected reported claims; `tests/test_r13_coverage.py` recomputes every Phase 5 p, corrected p and decision independently and tests the Phase 6/7 helpers: all reported values reproduced. R-14 affects none: controls used are complete and clean; the modified-checkout ledger migration was reproduced exactly from committed code. Details: `registers/review_followups.md`.
- Second adversarial review of the Phase 9 outputs, 2026-12-23/24 (PI: "Run the review"; fresh-context subagent; protocol `configs/phase9/review2_protocol.yaml` committed first). 14 findings (9 major, 5 minor, none critical); main-session check: 11 confirmed, 3 partly (`registers/review2_findings.csv`). Classifications unchanged under the Phase 9 protocol.
- Corrections APPLIED 2026-12-24 (PI: "Apply corrections"): new results `results/phase9/corrections.json`, `results/phase9/r14_reproduce.json` (stored results only, no solver, no ledger rows); claims extended; both templates rewritten; `experiments/phase9_checks.py` strengthened with a dated note in `configs/phase9/protocol.yaml`; tests added. Main changes to what the reports say: the decision rule and compatibility test cannot be met by any data at the current trial count; power figures replaced by matched-control figures with intervals; seed sensitivity, the single-reading Z13 configuration, blind-test precision, Phase 7 reasons and review/replication scope are now stated.
- OPEN for the PI (disclosed in the technical report, nothing changed): F-05 (Phase 9 rule for COMPATIBLE BUT NONUNIQUE against the preregistration's wording, and the sensitivity rule's code against its text); F-09(e) (ledger rows for the Phase 7 pattern-fitting search).
- Not done: per-phase reports not regenerated; current analysis, Amendment 4 and Phase 9 not replicated from a clean checkout.

## Next
- Phase 8 fixes APPLIED 2026-12-21 (PI: "Apply the fixes"); report `reports/phase8_fixes.md` (generated). R-06/R-07: 21 re-keyed primary rows and 56 admissibility rows appended (ledger 160 -> 237 rows). P8-REP-01: environment record refreshed. R-03: Phase 5 analysis re-stated at the current denominator. R-04: Amendment 3 (dated, written after target results; disclosed) replaced C1 with matched C1m_surjective; controls run on Actions (run 50877441388, within budget). No classification changed; Z32's Phase 5 low p (0.0086) came from the unmatched C1 control. Findings R-01/R-02 (test power) stand.
- PI decisions pending: release of `private/phase5/`, `private/phase6/` outputs; candidate amendments A-1 to A-4.
- Amendment 4 (radians) FROZEN 2026-12-21 at N = 30,000 (`configs/prereg/amendment4_radians.yaml`, sha256 2759ea389825...). Step 0 done 2026-12-21: postscript image downloaded and hashed (sources/SOURCES.md); the Praetorian post was read and, under the frozen Phase 7 collection rule, EXCLUDED (no stated plaintext; geometric method, not executed under the safety rule), logged in configs/phase7/search_log.yaml, so no PC-009 exists. Step 1 done 2026-12-21 (corpus text only, no Z32 solve): 36-symbol order-5 model built and hashed (results/amendment4/model36.json, sha256 eebc5739..., held-out 2.59 bits/symbol); crib-constrained solver and 36-symbol support added with Phase 5 output verified bit-identical; 99 tests pass. Solver gate (results/amendment4/solver_gate.json, seed 2026122202, 200 replicates each) PASSED: best >= truth 1.00 (A1), 1.00 (A2), 0.995 (A3) vs 0.90. OBSERVATION: exact recovery 0.00 in all three and crib-position recovery 0.07 (A1) and 0.04 (A2), near the chance rate of about 1 in 26, so the solver finds higher-scoring wrong readings that also contain the crib; a warning sign for step 2 power. Gate CPU per solve (5.2-7.2 s) was inflated by memory swapping on the 8 GB Mac and is not a cost estimate; step 3 measures cost on Actions. Open decision for step 2: amendment 4 says A2 positives are 'windows containing inches', but held-out Brown has only 8 occurrences (the full corpus has 103, 95 of them in the model's training text). PI decision 2026-12-21 ("Use held-out only"): A2 positives come from the 7 held-out tokens of 'inches' (dated note in PREREGISTRATION.md section 13). Step 2 prepared: experiments/amend4_step2.py, configs/amendment4/step2_*.yaml, .github/workflows/amend4-power.yml (36 jobs: 3 configurations x 1,000 positives + 5,000 C1m nulls, canonical variant, seed 2026122201); tested locally on 4 replicates each and shown independent of the job split. Next: PI pushes main and publishes run/amend4-power. Original note: Radians amendment (PI request 2026-12-20): draft after Phase 8 as a dated, preregistered amendment (numeric/mixed plaintext alphabet for Z32, crib test with the postscript's words, the ambiguous "4/&/+" mark as variants), sized so its decision rule is attainable (finding R-01). Safety rules unchanged: no angles, distances or locations derived. Postscript image provenance (2026-12-21): the PI's image is a secondary web copy hosted by Praetorian (post "A Possible Solution to the Zodiac Killer Z32 Cipher", N. Sportsman, dated 2026-04-01; images uploaded 2025-03), uncaptioned and uncredited; a first-generation copy is still missing (G-002). That post is itself a Z32 solution claim not in the Phase 7 audit (site blocked automated fetching in Phase 7); add it by a logged change, plaintext and location content to `private/` only.
- Amendment 4 step 2 DONE 2026-12-22 (Actions run 50981274449, commit 662627b, 36/36 chunks, 9.5 CPU-h of 40; corpus and decoys only, no Z32 solve). Power proxy 0 for A1 (RADIANS), A2 (INCHES), A3 (letters+digits), so all three are UNTESTABLE AT THIS LENGTH under the frozen rule; steps 3-6 do not run. H-011 and H-012 recorded as such. Report: reports/amendment4_radians.md (generated). Amendment 4 is closed. No ledger rows (no target configuration run). Supplementary 2026-12-22 (PI request, dated note in PREREGISTRATION.md written after the verdicts): power with 95% Clopper-Pearson intervals, overlapping source windows counted once (results/amendment4/power_intervals.json, re-analysis only, no solving). Cluster upper bounds: A1 0.004, A3 0.008, A2 0.52 (only 5 independent passages from the 7 held-out INCHES tokens; the PI's '8' is 7 plus a WINCHESTER match). Frozen verdicts unchanged; the A2 verdict is weak. Amendment 4 and Phase 9 reports regenerated.
- PI decisions 2026-12-22: private Phase 5 and 6 outputs NOT released (no evidential weight; Z32 ones include place-like fragments; the public summary describes them without showing them). Candidate amendments A-1, A-2, A-4 HELD. Sundberg & Thelin (2014) Z32 claim and the 2023 paper: not mentioned in any report, so not audited; left for later (audit method-only first if a future update mentions them).

## Reproduce
`make setup && make phase0` (requires the git-ignored `sources/prior_ai/` folder), then `make phase1` (requires the git-ignored published files listed in `sources/SOURCES.md`), then `make phase2` (also requires `corpora/brown_raw/brown.zip`; see `corpora/PROVENANCE_brown.md`), then `make phase3`, then `make phase4`, then the Phase 5 Actions workflows and `make phase5-local`, then `make phase6`, then `make phase7`, then `make phase8-claims` and `make phase8-compare` (Phase 8 replication: `configs/phase8/protocol.yaml`) (needs the git-ignored `sources/prior_claims/` pages and `private/phase7/claims_private.yaml`).
