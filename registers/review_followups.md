# Review follow-ups (after Phase 9)

Dated resolutions of Phase 8 review findings that were left open at Phase 9. `registers/review_findings.csv` is not
edited, so its row count (reported as a claim) is unchanged.

## 2026-12-22 — PI instruction: "Does either finding affect any statement in the public summary or claims ledger? If yes, fix it. If no, log it and move on."

### R-13 (missing unit tests) — AFFECTS reported statements → FIXED
- The untested code produces reported claims: Phase 5 decision outcomes, raw and corrected p-values and the
  compatibility test (claims P5-1 to P5-10, used in the public summary), the Phase 6 corrected p (P6-1) and the
  Phase 7 classification counts (P7-1 to P7-4, used in the public summary).
- Fix: `tests/test_r13_coverage.py` (14 tests): control generation (C1, C1m, C2), the p-value and max-z statistics,
  an independent recomputation of every stored Phase 5 p, corrected p, pass flag, decision and compatibility outcome
  from the stored control and target scores (both ciphers, every variant and family), the Phase 6 decipher/segment/
  null-key helpers and its stated correction, and the Phase 7 conflict, pattern and window-count helpers plus the
  consistency of the reported counts with the per-claim classifications.
- Outcome: all pass; every recomputed value equals the reported one. No reported number changed.
- Not covered: C3 and C4 control generation (they need git-ignored corpora/sources; exercised by the solver gates
  and by the Phase 8 replication), and the Phase 7 classification rule inside `main()` (its inputs and outputs are tested).

### R-14 (lenient status check; dead code path; two results from modified checkouts) — DOES NOT AFFECT reported statements → LOGGED
- Status check: every control file read by the current analysis (`results/phase8/fixes/analysis_amendment3.json`)
  has status `complete` and a clean checkout; now asserted by a test. The lenient check therefore changed nothing.
- Dead `solver_by_cipher` path: never executed; no result depends on it.
- `results/phase5/amendment1_gate_diagnostic2.json` (modified checkout): not a source of any claim.
- `results/phase0/ledger_migrate_denominator.json` (modified checkout): the ledger feeds the trial counts and corrected
  p-values. Re-running the migration code as committed in c2fd563 on the pre-migration ledger from 6c91cd8 (sha256
  ed16a362…) in a scratch copy reproduced the recorded run exactly: 26 rows migrated, ledger sha256 after
  6c148fb9…, denominator 13. The modified checkout did not change the ledger.
- Code not changed (the PI's rule: log and move on).

## Second adversarial review of the Phase 9 outputs (2026-12-24)

- Protocol `configs/phase9/review2_protocol.yaml` (committed before the reviewer ran). 14 findings, each checked by
  the main session: `registers/review2_findings.csv` (outcome, and action taken).
- Corrections applied 2026-12-24 on the PI's instruction ("Apply corrections"): wording, claims and checks. Values
  come from `results/phase9/review2_checks.json`, `results/phase9/corrections.json` and
  `results/phase9/r14_reproduce.json` (stored results only; no solver run; no ledger row).
- R-14 follow-up: the hand check recorded above is now reproduced by `experiments/phase9_r14_reproduce.py`
  (`results/phase9/r14_reproduce.json`).
- F-05 DECIDED 2026-12-24 by the PI ("Keep current rule"): the Phase 9 rule for COMPATIBLE BUT NONUNIQUE stands; dated
  note in `configs/phase9/protocol.yaml`. Earlier entry, kept for the record: OPEN, for the PI: F-05 and F-09(e) (trial-ledger rows for the Phase 7 pattern-fitting
  search). Both are disclosed in the technical report and nothing was changed for them.
- Not done: the per-phase reports were not regenerated; the current analysis, Amendment 4 and Phase 9 have not been
  replicated from a clean checkout.
