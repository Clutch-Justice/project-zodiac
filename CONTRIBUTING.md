# Contributing to Project Zodiac

Thank you for wanting to help. This project lives or dies on discipline, so these rules are firm.

## The ten commitments

1. No predetermined suspect.
2. No preferred plaintext.
3. No encryption rules reverse-engineered to produce a desired answer.
4. No changes to symbols or transcriptions without a written, image-based justification.
5. No coincidence presented as evidence. A result counts only if it beats matched controls.
6. No claims of success the evidence does not support.
7. No hiding negative results.
8. No speculation presented as fact. Label statements as fact, observation, assumption, hypothesis, or conclusion.
9. No claiming an experiment ran unless its output is in `results/` and its row is in the trial ledger.
10. No accusing, naming, or implicating any person based on a cipher reading.

## What gets closed on sight

- Pull requests or issues that add suspect names, suspect-derived word lists, or "this proves it was X" claims before Phase 7.
- Anything that derives coordinates, bearings, distances, or a specific location from the Z32 cipher or map. Report those privately instead (see SENSITIVE_FINDINGS.md).
- Solutions without code, or code without a seed and config.
- Harassment of anyone, including other researchers and people named in past theories.

## How to contribute

**Propose a method or hypothesis:** open a "Method proposal" issue. Include what it predicts and what result would falsify it. Proposals made after looking at a candidate output are labeled exploratory.

**Replicate a result:** open a "Replication report" issue with your environment, seed, and output. Failed replications are especially welcome.

**Audit a published claim (Phase 7 and later):** open a "Prior claim audit" issue.

**Fix a source or transcription:** open a "Source correction" issue with the image and the reasoning.

**Code:** fork, branch, add tests, and open a pull request using the template. Every experiment script takes `--seed` and `--config` and writes JSON to `results/` with the config hash, seed, and git commit.

## Using AI tools

AI assistance is welcome and must be disclosed in your PR or issue. AI-generated hypotheses are hypotheses. AI-reported numbers count only after the code that produced them runs in this repository.

## Credit

Contributors are credited in reports and on Clutch Justice when their work is used, including replications that disprove things.
