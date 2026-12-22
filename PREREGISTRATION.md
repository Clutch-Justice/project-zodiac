# PREREGISTRATION: confirmatory searches on Z13 and Z32 (Phase 5)

- **Version:** 1, written 2026-12-20 in Phase 4.
- **Locked at commit:** the commit that adds this file. Its hash is recorded in `STATE.md`.
- **Frozen parameters:** `configs/prereg/phase5.yaml`, sha256 `37fc3689158f1ec8ff95adbc108407235b277f874259be01913de86b21d63e13`. Where this document and that file differ, the file governs, and the difference is reported as an error.
- **Before this commit:** no solver, scorer or search had been run on Z13 or Z32 in this project. The only target rows in `registers/trial_ledger.csv` are the 13 counted Phase 0 re-runs of prior AI work (Z13) and their uncounted duplicates. Phase 3 used only lengths, repeat patterns and alphabet sizes. Phase 4 ran design checks on controls only (`experiments/phase4_feasibility.py`, `results/phase4/feasibility.json`): random sequences and held-out English, using only the (N, S) pairs of the frozen variants.

Labels follow CLAUDE.md section 1. Everything in this document is a plan (ASSUMPTION or HYPOTHESIS) unless marked otherwise.

---

## 1. Questions

1. **Primary.** For each cipher, does the best solver output under the preregistered families score higher than the same pipeline produces on matched negative controls, for every frozen transcription variant? (Decision rule, section 6.)
2. **Secondary.** Is the target's best output more English-like than structure-matched non-language sequences (compatibility, section 7)?
3. **Descriptive.** How many distinct plaintexts does each family admit near the best score, for the target and for controls (section 8)?
4. **Structural.** Do the repetition counts of Z13 and Z32 fit the prior AI hypotheses H-001 and H-003 (section 9)?

## 2. Method families and parameter ranges

All families encipher a 26-letter plaintext (A-Z, no spaces). The only nulls are those in the frozen variants.

| Family | Key | Constraint | Z13 | Z32 |
|---|---|---|---|---|
| monoalphabetic | one letter per symbol | different symbols get different letters | yes | excluded: 27-29 distinct symbols, more than 26 (Phase 3) |
| homophonic | one letter per symbol | none (several symbols may share a letter) | yes | yes |
| periodic_p2 | one alphabet per position mod 2 | injective within each class | yes | yes |
| periodic_p3 | one alphabet per position mod 3 | injective within each class | yes | yes |

That gives 4 configurations per Z13 variant and 3 per Z32 variant.

**Excluded from the confirmatory set, with reasons** (CONCLUSION from Phase 3 unless stated):
- **Transposition on top of substitution.** Phase 3 shows non-uniqueness for every family and variant, so no confirmatory test could be decisive. It moves to Phase 6 (exploratory).
- **Plaintext alphabets beyond 26 letters for Z32.** No documented scoring model exists for mixed letter/digit text, and Phase 3 shows non-uniqueness in every scenario. Source gap G-002 (the July 26, 1970 letter) remains open.
- **Periods above 3.** Phase 3 shows non-uniqueness for p = 3 and above. p = 3 is kept as a representative.
- **Joint Z13+Z32 models.** These would need a dated amendment that fixes a penalty (MDL or BIC) first.

## 3. Transcription variants (frozen in Phase 1)

| Variant | N | Distinct | Repeat profile |
|---|---|---|---|
| Z13.canonical | 13 | 8 | 3,2,2,2,1,1,1,1 |
| Z13.circles_distinct | 13 | 10 | 2,2,2,1x7 |
| Z13.crosshair_null | 12 | 7 | 3,2,2,2,1,1,1 |
| Z13.circles_distinct+crosshair_null | 12 | 9 | 2,2,2,1x6 |
| Z32.canonical | 32 | 29 | 2,2,2,1x26 |
| Z32.crosshair_null | 31 | 28 | 2,2,2,1x25 |
| Z32.squares_merged | 32 | 28 | 2,2,2,2,1x24 |
| Z32.crosshair_null+squares_merged | 31 | 27 | 2,2,2,2,1x23 |

(OBSERVATION, from `transcriptions/Z13.json` and `transcriptions/Z32.json`.) Symbols are the stable glyph IDs. Adding a variant later is a new trial family and needs an amendment.

## 4. Corpora (frozen)

- **Brown Corpus** (Francis and Kucera, texts printed in 1961). NLTK copy, sha256 `9b275f9b3b95d7bd66ccfb7cd259f445a13bbe5d1f4107aba09fd3e8364bafa6`. Provenance is in `corpora/PROVENANCE_brown.md`.
- **Split:** samples whose id ends in 0 are held out. Training samples build the language model. Held-out samples supply the English plaintexts for controls, so the model never scores text it was trained on.
- **Names:** proper-noun tokens from the Brown tags (tag begins `np`, alphabetic only), held-out split, drawn with corpus frequency. This is a general-purpose 1961 source, not built from suspect lists, forums or solution pages. OBSERVATION (`results/phase4/feasibility.json`): 7,805 distinct proper-noun forms in the whole corpus, 1,126 in the held-out split.
- **No other corpus is used.** There is no author-specific model (source gap G-007).

## 5. Primary scoring function and test statistic

- **Score:** the Phase 2 letter 5-gram model with interpolated Witten-Bell smoothing, trained on the Brown training split. File `corpora/models/brown_order5.npz`, sha256 `318b5ab7f827d95c00506df447acc24e0d09206e9d1f43c4c03dd43b25080678`. Phase 5 must verify this hash before running.
- **Solver:**
  - The Phase 2 annealed Gibbs sampler with 3 restarts and 40 sweeps.
  - Temperature runs from 0.05 x N down to 0.0025 x N, as in Phase 2.
  - For injective families, letters already used by another symbol of the same class get probability zero.
  - Target and every control replicate get identical settings.
- **Statistic:**
  - Per configuration, s = (best total log10 score) / N.
  - z standardises s against the replicates of the same control family, variant and configuration.
  - T_v is the maximum z over the variant's configurations (max-T).
  - p_{v,f} = (1 + replicates of family f with T_v >= the target's T_v) / (n_f + 1).

## 6. Decision rule (primary)

- **Multiplicity:**
  - Max-T covers the configurations of each variant.
  - Every other counted ledger row for the same cipher is covered by Bonferroni, B = 1 + (other counted rows for that cipher). At registration Z13 has B = 15 (13 Phase 0 rows plus 1 structural test, plus 1) and Z32 has B = 2.
  - The corrected p is min(1, B x p_{v,f}).
  - If the ledger grows in later phases, B is recomputed and the results are restated.
- **STATISTICALLY PROMISING** requires, for a cipher:
  - corrected p_{v,f} < 0.001 for **every** frozen variant v **and every** control family f (intersection-union, so no further correction), **and**
  - no discretionary exception: no manual edit of an output, no rule added after seeing output, no variant dropped.
- **Otherwise** the cipher is not statistically promising, and its classification follows Phase 3 and CLAUDE.md Phase 9.
- **Attainability** (arithmetic): the smallest possible p is 1/(n+1). With 16,000 Z13 replicates, B x p can reach 9.4 x 10^-4 < 0.001. With 10,000 Z32 replicates and B = 2, it can reach 2.0 x 10^-4.
- **Sensitivity:** pure Bonferroni over all counted ledger rows is also reported but not used.
- **Power** (stated in advance): C3 replicates are genuine English enciphered by the tested families. A genuine but ordinary English plaintext would therefore sit inside the C3 distribution, and this rule is not expected to be met by it. This is intended. Phase 3 shows that a genuine plaintext cannot be singled out at these lengths, and the rule asks for exactly that.

## 7. Secondary analysis: compatibility (never used for the decision)

- **Comparison:** the target against C1 and C2 only, with the same p and correction.
- **Interpretation:** if every variant beats both families, the target is "compatible with enciphered language under the configuration". That is not evidence for any particular plaintext.
- **Also reported:** the target's percentile within C3.

## 8. Admissibility: how many plaintexts each family admits (descriptive)

- **Runs:** each target configuration is re-run with 50 restarts. The output lists the number of distinct plaintexts within 2.0 log10 (a likelihood factor of 100) of the best.
- **Word coverage:** the share of letters covered by a greedy longest match of Brown training words of 3 or more letters. An output with coverage >= 0.80 counts as "meaningful-looking". This is a proxy and is never used in the decision.
- **Controls:** the same is reported for 100 C3 replicates per variant and configuration.

## 9. Negative controls (CLAUDE.md section 4)

**Matching:** each replicate is generated separately for each variant, matched to its N and distinct-symbol count S. It runs through every configuration of the cipher with identical settings and budget.

| Family | Construction | Replicates |
|---|---|---|
| C1 uniform | N symbols drawn uniformly from S symbols | 16,000 (Z13), 10,000 (Z32) |
| C2 profile | random permutation of the variant's own sequence (exact frequency profile) | same |
| C3 English | held-out Brown running text, whole-word phrase, or concatenated proper nouns (equal probability), enciphered with a random key by a tested family. The family is drawn first, then plaintext and key are redrawn within it until accepted. Homophonic keys: K uniform in [26, 100], homophones per letter in proportion to Brown letter frequency. Accepted only if the ciphertext has exactly S distinct symbols. | same |
| C4 Zodiac | length-N windows of Z408 (solved part, positions 1-390) and of Z340 as written | same |

**Deviations stated in advance:**
- **C4 is not matched in S.** The Zodiac's own ciphers rarely repeat as much as Z13 does. C4 windows also overlap and recur, so its replicates are not independent. C4 is reported as such.
- **C3 rejection sampling is selective.** OBSERVATION (`results/phase4/feasibility.json`, held-out running text, 20,000 draws per (N, S)): exact-S acceptance ranges from about 16% (Z13 canonical, monoalphabetic) down to 0.35% (homophonic) and, for Z32 canonical under period-2, about 5 in 100,000. Accepted replicates are therefore unusual draws (small homophonic keys; for Z32 period-2, plaintexts with unusually many distinct letters per class). This is the intended consequence of matching S, not a defect. If the Phase 5 pilot measures acceptance below 1e-5 for any family and variant, Phase 5 stops for an amendment before any target run.

**Also reported for each family:**
- false-positive rate: the share of replicates that would be declared promising as targets (leave-one-out);
- the empirical p-value distribution;
- effect sizes;
- the share of "meaningful-looking" outputs;
- a human-readable sample of the 20 best-scoring control outputs.

## 10. Hypotheses and what falsifies them

| ID | Test in Phase 5 | Falsified (or not supported) if |
|---|---|---|
| H-001 (Z13 fits simple or low-homophone substitution, not Z408-style cycling) | S1: equal-symbol pairs in Z13 vs 100,000 simulations (Brown held-out text) under one symbol per letter, Z408 homophone counts used at random, and Z408 counts in strict rotation | under strict rotation, P(pairs >= Z13's) >= 0.05 for the canonical variant, OR under one symbol per letter, P < 0.01 for every variant |
| H-002 (Z32 is not simple substitution of 26 letters) | none (arithmetic, Phase 3) | a new transcription with 26 or fewer distinct symbols, or a larger plaintext alphabet (amendment needed) |
| H-003 (Z32's low repetition fits homophonic encipherment) | S2: equal-symbol pairs in Z32 vs 100,000 simulations under Z340 counts at random, Z340 counts in rotation, and Z408 counts in rotation | P(pairs <= Z32's) < 0.01 under all three models for the canonical variant |
| H-004 (Z340 homophones chosen after transposition) | none: exploratory, Phase 6 | not tested here |
| H-005 (Z13 unique only if very predictable) | none (Phase 3 arithmetic). Admissibility counts are reported alongside. | a documented entropy estimate for short Zodiac-style text well below the crossover |
| H-006 (new): Z13 is a substitution cipher of English under one of the preregistered families, with a plaintext distinguishable from chance | the primary rule (section 6) | the rule is not met. Then H-006 is "not supported", not "false", because of the power note. |
| H-007 (new): the same for Z32 | the primary rule | as for H-006 |

## 11. Compute budget, gates, order of work and seeds

**Budget measure:** summed worker CPU time, which keeps counting correctly if the machine sleeps; wall time is recorded too. n_jobs = 5, sized to the machine's 8 GB of memory after Phase 2. OBSERVATION (`results/phase4/feasibility.json`, random sequences): about 0.02 CPU-s per 13-symbol solve and 0.06 per 32-symbol solve, so each control family is expected to need about 2 CPU-hours.

| Step | Budget (CPU-hours) | Gate |
|---|---|---|
| 1. Solver gate | 1 | The injective solver, on 200 monoalphabetic C3 controls of length 13, reaches best >= truth in at least 90%. Otherwise amend (raise sweeps) before any target run. |
| 2. Pilot timing | 1 | 200 control replicates per cipher. If projected totals exceed the budgets below, amend first. |
| 3. Controls, Z13 | 6 per family | |
| 4. Controls, Z32 | 6 per family | |
| 5. Targets | 1 | Run only after steps 1-4 are complete and written to `results/`. |
| 6. Structural tests S1, S2 | 1 | |
| 7. Admissibility | 6 | |

- **Over budget:** a run over budget is reported as such. A run stopped early is reported as incomplete, never as exhaustive.
- **Seeds:** listed in the frozen file.
- **Ledger:** each target configuration (cipher x variant x family) gets a row in `registers/trial_ledger.csv`, plus one row per structural test. Controls are not ledger rows; they are the null.

## 12. Output handling, safety and suspect-blind rules

- **Target plaintexts:** the solver output strings for Z13 and Z32 are written only to `private/phase5/`, which is git-ignored. `results/` holds scores, statistics and sha256 hashes.
- **Release:** any release of a target string is a decision for the principal investigator, after a screen for names of real people and for location-like content.
- **Location-like output:** anything that appears to point to a real place stays in `private/` and is reported to the principal investigator (CLAUDE.md, Safety).
- **Control outputs** are public, because CLAUDE.md section 4 requires a sample of them.
- **No suspect material** is used or consulted until Phase 7.

## 13. Amendments

Any change to this document or to the frozen file after the lock commit needs:
- a dated entry below that states what changed, why, and whether target output had been seen;
- the new sha256 of the frozen file.

Results from before an amendment stay in the ledger and in `results/`.

### Amendment log

#### Amendment 1 (2026-12-20): solver settings, scoring-model rounding, gate re-run, compute on GitHub Actions

- **File:** `configs/prereg/phase5_amendment1.yaml`, sha256 `679a921db28da0f854a156cb53062b48ab356fef9c735ed0095baa8c2142e995`. It is deep-merged over the frozen file by `src/zodiac/phase5.py`, which checks both hashes before every Phase 5 run.
- **Target output seen before this amendment:** none. No Z13 or Z32 target was solved or scored, and no Phase 5 ledger row exists.
- **Why:**
  1. The preregistered solver gate failed (section 11 step 1): best >= truth in 0.57 of 200 controls against 0.90 (`results/phase5/solver_gate.json`).
  2. The prescribed remedy, raising sweeps, did not reach 0.90 in controls-only diagnostics (`results/phase5/amendment1_gate_diagnostic.json`, `..._diagnostic2.json`). Many restarts did (`..._diagnostic3.json`: 100 restarts x 100 sweeps, 0.93-0.98 on the configurations tested).
  3. At those settings the preregistered replicate counts need far more CPU than budgeted. The principal investigator decided that the control solves run on GitHub Actions rather than on their Mac, with option 2 (100 restarts everywhere) if its estimated wall-clock time on Actions is under 48 hours. The estimate is about 4.9 hours (`results/phase5/benchmark_actions.json`, `results/phase5/actions_plan.json`), so option 2 applies.
  4. The language model rebuilt on a Linux runner differs from the macOS build in the last bit of some float64 values (`results/ci/prepare_inputs_actions_run50652844846.json` against `results/ci/prepare_inputs_mac_reference.json`). Rounded to float32 the two builds are identical.
- **What changes:**
  1. **Solver:** 100 restarts x 100 sweeps for both ciphers; starting temperature 0.5 per letter (was 0.05); restarts run in lockstep by `solver.gibbs_anneal_batched`. This is the same sampler and conditional distribution, with a different random stream from the sequential implementation.
  2. **Scoring model:** the Phase 2 model with every value rounded to float32 precision (sha256 `64395308...`), which is byte-identical on both platforms. It changes each log10 probability by at most about 1e-7 relative.
  3. **Admissibility:** 100 restarts x 100 sweeps.
  4. **Gate re-run before anything else:** every preregistered configuration (7), 200 C3 controls each, fresh seed 2026122103, threshold 0.90 per configuration. If any configuration is below 0.90, nothing further runs until a new amendment.
  5. **Where things run:**
     - Gate, pilot, control solves and control-side admissibility run on GitHub Actions standard runners: a matrix of chunk jobs, the same commit, pinned environment, hash-checked inputs, per-replicate seeds that do not depend on the split, and a merge that refuses incomplete or mixed input.
     - Target solves and target-side admissibility run locally only, because a public runner's logs and artifacts are public. The scripts refuse to run on CI.
  6. **Budgets** are restated in the amendment file (CPU-hours on runner CPUs; n_jobs = 4).
- **What does not change:** families, variants, corpora, statistic, decision rule, control design, replicate counts, falsification criteria, and output-handling rules.
- **Cross-platform check:** the gate workflow re-solves the first 8 replicates of two control families, and the same chunks are solved locally. Any difference is reported. Bit-identical results across macOS and Linux are not guaranteed, because maths libraries differ; within Actions every run is reproducible from the commit.

#### Amendment 2 (2026-12-20): Z32 control budget and pilot-sized Actions matrix

- **File:** `configs/prereg/phase5_amendment2.yaml`, sha256 `5009115bd73465d5b00106605eb89320897d2461739647eec7d4a8171a02b9cc`, applied after amendment 1.
- **Target output seen before this amendment:** none. No control solve or Z13/Z32 target run had started.
- **Why:** section 11 step 2 requires an amendment when the pilot's projected cost exceeds a budget. The Actions pilot (`results/phase5/pilot.json`, run 50654535102) projected 82.3 CPU-hours for Z32 real-English decoys (C3) against the amendment-1 budget of 80. Those decoys cost more because period-2 decoys matched to Z32's symbol count are rare: about 2.5 in 100,000 draws are accepted, still above the 1-in-100,000 stop floor. The same run passed the amended solver gate (7 of 7 configurations at 0.93 or above) and reproduced 16 control replicates bit-identically against a Mac run of the same commit.
- **What changes:**
  1. The Z32 per-family control budget rises from 80 to 110 CPU-hours (the pilot's highest projection plus 25%).
  2. The Actions matrix is sized from the pilot's measured cost per replicate: 68 jobs, at most about 2.5 hours each, about 8.2 hours of wall-clock time in all (`results/phase5/actions_plan_amendment2.json`). Option 2 still applies, being under 48 hours.
- **What does not change:** everything else in the preregistration and amendment 1, including solver settings, decoys, replicate counts and the decision rule.

#### Amendment 3 (2026-12-21): matched uniform control (Phase 8 finding R-04)

- **File:** `configs/prereg/phase5_amendment3.yaml`, sha256 `7add18522458f4f7a3815ff99714b58e212d2fb644461f5926ce0b0395625b81`, loaded only by the C1m control solves and the amended analyses (not merged into earlier runs).
- **Target output seen before this amendment:** yes. Written after the Phase 5 target results, because the adversarial review found the C1 control unmatched in distinct-symbol count and repeats. Disclosed in the file.
- **What changes:** C1 is replaced by C1m_surjective (same length and exactly the same number of distinct symbols) in the amended analyses. The original C1 analysis is kept and reported (`reports/phase8_fixes.md`).
- **What does not change:** solver, other control families, statistic, decision rule.

#### Amendment 4 (2026-12-21): the "Radians" postscript as a test of Z32 (hypotheses H-011, H-012)

- **File:** `configs/prereg/amendment4_radians.yaml`, sha256 `2759ea389825c6b3510c90c2dfff2c00a9f18513372d1a0254af6dbed7a25e56`, checked by `src/zodiac/phase5.py` (AMENDMENT4).
- **Target output seen before this amendment:** Phase 5 target outputs exist in `private/` unread; no Z32 solve under any new configuration has run. The crib words come from the July 26, 1970 postscript.
- **What it adds:** for Z32 only, homophonic family, three configurations (crib RADIANS, crib INCHES, letters plus digits), all four variants, the four amendment-3 control families at N = 30,000 replicates each (so the rule is attainable at B up to 26), a power gate on synthetic positives before any target solve, and the PC-009 prior-claim addition. Geometric or map readings are excluded by the safety rules.
- **What does not change:** statistic, decision rule (corrected p < 0.001 against every family, on every variant, no exceptions), output-handling rules.

- **Dated note, 2026-12-21 (before step 2 ran; no target output involved):** two details of step 2 that the frozen file leaves open, fixed in `configs/amendment4/step2_chunk.yaml`.
  1. *A2 positive source.* The file says A2 positives are "windows containing 'inches'". The held-out Brown text (sample ids ending in 0) has 7 tokens equal to "inches" (an 8th match of the letters is inside WINCHESTER and is not the word); the other 95 occurrences are in the scoring model's training text. PI decision (2026-12-21, "Use held-out only"): use the 7 held-out tokens only, giving at most 189 distinct windows for the 1,000 positives (keys differ). The step-1 solver gate wrote INCHES over a random window position instead; that run is unchanged.
  2. *Matching.* Positives and the 5,000-replicate C1m pilot null are matched to the canonical Z32 variant (length 32, 29 distinct symbols), as the Phase 5 gate was; all four variants would exceed the 40 CPU-hour budget.

- **Dated note, 2026-12-22 (AFTER step 2 results were known; PI request; supplementary reporting only):** the principal investigator asked that power be reported with an interval and that overlapping source windows not be counted as independent. This adds a re-analysis of the existing step 2 chunk files (`experiments/amend4_power_intervals.py`); it does not re-run any solve, touch Z32, or change the frozen verdict rule (point power proxy < 0.50 → UNTESTABLE AT THIS LENGTH).
  1. *Clusters.* Positives are grouped into clusters of overlapping plaintext windows (a window is the 32 characters starting at its recorded `source` offset; windows sharing any character are linked, transitively). Each cluster counts once.
  2. *Interval.* Two-sided 95% Clopper–Pearson interval for the power proxy, computed twice: per positive (naive) and per cluster (a cluster counts as a success if any of its positives beats the null maximum; this can only raise the estimate, so its upper bound is conservative).
  3. *A2 occurrences.* The PI's request referred to 8 held-out INCHES occurrences; there are 7 (the 8th letter match is inside WINCHESTER), as recorded in the 2026-12-21 note. 7 are used.
  4. Because the verdicts were known before this note, any change it suggests is EXPLORATORY and is reported, not applied.
