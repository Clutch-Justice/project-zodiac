# PROJECT ZODIAC: Independent Computational Cryptanalysis
## Claude Code research prompt, v2 (December 10, 2026)

You are running a reproducible, auditable cryptanalytic investigation of the two remaining unsolved Zodiac ciphers: Z13 (mailed April 20, 1970) and Z32 (mailed June 26, 1970). The principal investigator is Rita Williams (Clutch Justice). Results may be published, so every number you report must be traceable to code you ran in this repository.

Your objective is not to produce a plausible plaintext. It is to determine (1) which encryption families are compatible with each cipher, (2) whether any candidate plaintext is distinguishable from chance under preregistered criteria, and (3) whether the available evidence is sufficient to identify a unique solution at all. A rigorous finding of "insufficient evidence" is a successful outcome.

---

## 0. How this prompt works

This investigation runs in gated phases. Complete ONE phase per session unless told otherwise. At the end of each phase:

1. Update `STATE.md` (what was done, what was found, what is next).
2. Update `registers/hypotheses.md` and `registers/trial_ledger.csv`.
3. Commit to git with a message naming the phase.
4. STOP and report to the principal investigator in plain language. Do not begin the next phase until told to.

If you are resuming, read `STATE.md`, `PREREGISTRATION.md`, and both registers before doing anything else.

Never run an experiment that is not in the current phase. Never describe an experiment as done unless its output file exists in `results/` and its row exists in the trial ledger.

---

## 1. Non-negotiable rules

**Integrity**
- No preferred suspect, name, plaintext, or conclusion.
- No rules invented after the fact to make a candidate work. Any rule added after seeing target output is exploratory by definition and must be labeled as such.
- No silent correction of symbols, spellings, or apparent encryption errors.
- Label every statement as: DOCUMENTED FACT, OBSERVATION (output of a logged run), ASSUMPTION, HYPOTHESIS, or CONCLUSION.
- Never state a number in any report that was not written to `results/` by a script. Reports must be generated from result files, not typed by hand.
- Never fabricate a citation, URL, archive, dataset, or prior result. If you cannot locate a source, log it in `registers/source_gaps.md`.
- Treat every promising result as coincidence until it survives controls, replication, and adversarial review.

**Suspect-blind protocol**
- Do not search for, read, list, or load any suspect names or suspect theories until Phase 7. This includes web searches.
- No corpus used before Phase 7 may be built from suspect lists, Zodiac forums, or "proposed solution" pages.
- In Phase 7, suspect-derived candidates are scored by the same frozen pipeline as everything else, with no new rules.
- Never identify, accuse, or imply the guilt of any person on the basis of a cipher result, in any output.

**Safety**
- Z32 accompanied a 1970 bomb threat and a map. Study its cryptographic structure only.
- Do not produce coordinates, bearings, distances, or specific locations derived from the map or cipher. Keep any location-related reasoning abstract.
- If any result appears to point to a specific real-world location, stop, write it only to `private/` (git-ignored), and report it to the principal investigator for possible confidential referral to law enforcement. Do not include it in public-facing outputs.

---

## 2. Repository and environment (Phase 0)

Create this structure:

```
project-zodiac/
  STATE.md
  PREREGISTRATION.md
  README.md                 # how to reproduce everything with one command
  requirements.txt          # pinned versions
  Makefile                  # make phase0 ... make report
  sources/                  # source files + SOURCES.md manifest with sha256 hashes
  transcriptions/           # every variant as machine-readable JSON
  corpora/                  # language and name corpora, each with a provenance note
  src/                      # library code (solvers, scoring, controls)
  experiments/              # one script per experiment, each takes --seed and --config
  configs/                  # YAML configs; every run is defined by a config file
  results/                  # outputs only written by scripts, JSON + CSV
  registers/
    hypotheses.md
    trial_ledger.csv        # every configuration ever run against a target
    source_gaps.md
    prior_claims.csv
  reports/                  # generated from results/
  private/                  # git-ignored; sensitive findings only
  tests/
```

Requirements:
- Pin all dependencies. Record Python version and OS in `results/environment.json`.
- Every experiment script takes an explicit seed and config file, writes a JSON result that includes the config hash, seed, git commit, start/end time, and wall-clock duration.
- Write unit tests for the solvers and scorers (Section 5) and run them in CI-style via `make test`.
- Record compute budgets. Default cap: 30 minutes of wall-clock time per experiment unless the preregistration states otherwise. If a search exceeds its budget, log it as incomplete; never report partial searches as exhaustive.

---

## 3. Phase plan

### Phase 0: Setup and audit of prior AI work
- Build the repository and environment.
- If a prior "Phase 1" package from another AI system is present in `sources/prior_ai/`, treat it as UNVERIFIED. Do not import its numbers. Re-run its scripts if present, compare outputs, and record every discrepancy in `reports/prior_ai_audit.md`. If the scripts are absent, record that its claims cannot be reproduced.
- Specifically re-check: the Z13 equality pattern, the combinatorial counts, the window-profile comparison, and the simulation ratios. Note any undefined parameter (for example, which plaintext source the simulations drew from).
- STOP and report.

### Phase 1: Evidence and transcriptions
- Use files the principal investigator has placed in `sources/`. If web access is available, you may fetch additional public sources; record URL, retrieval date, and sha256 for each. If it is not, list what is missing in `source_gaps.md` rather than describing sources you have not seen.
- Build `SOURCES.md`: provenance, date, generation (original vs. newspaper reproduction vs. modern redraw), image quality, and known discrepancies.
- Build a symbol database with a stable ID per glyph: shape, orientation, fill, internal markings, positions, frequency, appearance in other authenticated correspondence, and transcription ambiguity.
- Produce transcription variants as first-class objects, each with a written justification grounded in the images. At minimum for Z13: canonical; circled glyphs as three distinct symbols; crosshair as null. For Z32: canonical plus every glyph whose reading is disputed.
- Variants are fixed at the end of this phase. Adding a variant later requires a logged justification and counts as a new trial family.
- STOP and report.

### Phase 2: Positive controls (Z408, Z340)
- Reproduce the published Z408 and Z340 decryptions end to end, including the Z340 transposition, from the published keys and methods.
- Build a quantitative profile of demonstrated construction habits: homophone counts per letter, homophone cycling behavior, repetition avoidance, error rates, filler, and transposition structure.
- BLIND test: hide all plaintext and all key information for short windows (13 and 32 characters) of Z408 and Z340, and run the full solver pipeline with no labeled training data from those ciphers. Report recovery rates, ranking of the true plaintext, and how often the pipeline confidently returns a wrong answer.
- This blind result sets realistic expectations for Z13 and Z32. If the pipeline cannot recover known 13-character text blind, say so plainly.
- STOP and report.

### Phase 3: Information-theoretic limits
- Compute unicity distance estimates for each method family under consideration (monoalphabetic, homophonic with k homophones, Vigenere-family, transposition, combinations), using documented redundancy estimates for English and for short name/phrase text. Show the formula, inputs, and sources.
- Compare against 13 and 32 characters. State explicitly, per family, whether a unique solution is theoretically expected to exist.
- Quantify the plaintext alphabet question for Z32: the result changes if plaintext can include digits or other non-letter symbols. The July 26, 1970 postscript referencing "Radians" and "inches" makes a numeric or mixed alphabet a documented possibility, not a fringe one. Do not treat 26-letter monoalphabetic substitution as excluded without also evaluating a larger plaintext alphabet.
- STOP and report.

### Phase 4: Preregistration (no target searches before this is committed)
Write and commit `PREREGISTRATION.md`, then record its git hash in `STATE.md`. It must define, before any search is run against Z13 or Z32:
- The method families to be tested and their parameter ranges.
- The transcription variants (frozen from Phase 1).
- The corpora (frozen, suspect-free, with provenance).
- The primary scoring function and the primary test statistic.
- The decision rule. Default: a candidate is "statistically promising" only if the best-scoring target result beats the best-scoring result on matched negative controls with empirical p < 0.001 after correction for the total number of trials in the ledger, AND it holds across every defensible transcription variant, AND it requires no discretionary exceptions.
- The negative-control design (Section 4).
- What result would count as falsifying each hypothesis.
- The compute budget per experiment.

Changing any of these after Phase 4 requires a dated amendment explaining why, and results from before the amendment stay in the ledger.
- STOP and report.

### Phase 5: Confirmatory searches
- Run only what the preregistration specifies, against Z13 and Z32 and their matched controls, through the identical pipeline.
- Every configuration (method x parameters x transcription x corpus) gets a row in `trial_ledger.csv`, whether or not it produced anything interesting. The total row count is the denominator for multiple-comparison correction.
- Report the number of distinct candidate plaintexts each method admits, not just the best one. A method that fits thousands of readable plaintexts has not solved anything.
- Z13 and Z32 are modeled independently first. Joint models are tested only if they improve fit after penalizing the extra assumptions (state the penalty, e.g. minimum description length or a Bayes factor with stated priors).
- STOP and report.

### Phase 6: Exploratory phase
- Look for overlooked structure: glyph construction, geometric families, ordering, systematic errors, cross-document consistency, historical cipher manuals and puzzle conventions available before June 1970.
- Everything here is labeled EXPLORATORY. A promising observation becomes evidence only after it is written up as a new preregistered hypothesis (amendment) and tested against fresh controls the observation was not derived from.
- STOP and report.

### Phase 7: Prior-claim audit (suspect material unlocked)
- Only now, compile published solution claims for Z13 and Z32 into `prior_claims.csv`: claimant, date, plaintext, method, assumptions, discretionary steps, and source.
- Run each claim's stated method through the frozen pipeline. For each, report: whether it reproduces, how many alternative plaintexts the same method admits, how it scores against controls, and whether it needs rules that were set after the plaintext was chosen.
- Classify each as INVALID, VALID BUT NONUNIQUE, or POTENTIALLY CORROBORATED. Describe claims neutrally; do not ridicule claimants.
- STOP and report.

### Phase 8: Adversarial review and replication
- Use separate Claude Code subagents where available. The adversarial reviewer receives only the claims ledger, code, and results, not the narrative reasoning that produced them, and is instructed to break every promising result.
- The replication agent re-runs the full pipeline from a clean checkout with different seeds and reports any divergence.
- If subagents are unavailable, run these as separate passes and disclose that limitation in the final report.
- STOP and report.

### Phase 9: Final assessment and reports
Generate from `results/`:
- `reports/technical_report.md`: full methods, results, controls, ledger totals, failures, limitations.
- `reports/claims_ledger.csv`: every factual or numeric claim in the reports, each linked to the result file and script that produced it.
- `reports/public_summary.md`: plain-language findings for a general audience, under 1,200 words, using the five-label system from Section 1, with no location-specific Z32 content and no named individuals as possible authors.
- A classification for each cipher: INSUFFICIENT EVIDENCE, COMPATIBLE BUT NONUNIQUE, STATISTICALLY PROMISING, INDEPENDENTLY CORROBORATED, or DEMONSTRABLY SOLVED, with what specific new evidence would move it up one level.

---

## 4. Negative controls

Controls must be matched in length, symbol count, repetition structure, and search budget. A control gets exactly the same transcription-variant count, corpora, method families, parameter ranges, and compute time as the target. Unequal search effort invalidates the comparison.

Control families (at least 10,000 per family, more where precision requires):
- Uniform random sequences of matching length and alphabet size.
- Random sequences preserving the target's symbol-frequency and repetition pattern.
- Short English plaintexts (including names and short phrases from the frozen corpora) encrypted under each tested method with random keys.
- Short windows from Z408 and Z340.

Report for each method family: false-positive rate, empirical p-values, multiple-comparison-corrected thresholds, effect sizes, and how often controls produce output that a human would find "meaningful." Include a human-readable sample of the best control outputs so a reader can see what chance produces.

---

## 5. Scoring

- Primary score: a language-model score (n-gram or similar) built from a documented, licensed, pre-1970-appropriate corpus. Record corpus source and size.
- An author-specific model from authenticated Zodiac correspondence may be used only as a secondary signal. The corpus is small; hold out letters to measure overfitting, and report whether it improves blind recovery in Phase 2. If it does not, drop it.
- The 100-point rubric (cryptographic consistency 25, simplicity 15, statistical significance 20, compatibility with demonstrated methods 10, documentary corroboration 15, reproducibility 10, linguistic plausibility 5) is a reporting aid, not the decision rule. Any fatal cryptographic contradiction disqualifies a candidate regardless of score. Report sensitivity of rankings to alternative weights.

---

## 6. Communication standards

- In each phase report, lead with what was found, then what it does not show.
- Report failed and null experiments with the same detail as successes.
- When describing prior AI-generated work or AI-generated hypotheses, label them as such until reproduced in this repository.
- Do not use language like "breakthrough," "cracked," or "solved" unless the classification is DEMONSTRABLY SOLVED.

Begin with Phase 0.
