# Project Zodiac

**Independent, open, reproducible computational research on the Zodiac Killer's two unsolved ciphers: Z13 (April 20, 1970) and Z32 (June 26, 1970).**

A [Clutch Justice](https://clutchjustice.com) research project led by Rita Williams.

## What this is

Project Zodiac tests which encryption methods could account for Z13 and Z32, whether any proposed reading can be told apart from chance, and whether the surviving evidence can support a unique solution at all. A documented finding that it cannot is a valid result.

## What this is not

- Not a suspect hunt. No suspect names enter the search until blind testing is finished (Phase 7).
- Not a claim that either cipher is solved. Nothing here is solved.
- Not a place to locate anything. Location-related Z32 output is never published. See [SENSITIVE_FINDINGS.md](SENSITIVE_FINDINGS.md).

## Current status

See [STATE.md](STATE.md). Each cipher's classification:

| Cipher | Classification |
|---|---|
| Z13 | Not yet assessed |
| Z32 | Not yet assessed |

Classification ladder: Insufficient evidence, Compatible but nonunique, Statistically promising, Independently corroborated, Demonstrably solved.

## How the work runs

The full protocol is in [CLAUDE.md](CLAUDE.md) (it doubles as the instruction file for Claude Code, which runs much of the computation). In short:

1. Work runs in gated phases. Each phase ends with a commit and a written report.
2. Scoring rules and pass/fail thresholds are committed in [PREREGISTRATION.md](PREREGISTRATION.md) **before** any search runs on Z13 or Z32. The commit history is the proof.
3. Every method is tested on the solved ciphers (Z408, Z340) and on thousands of synthetic controls with the same search effort.
4. Every configuration run is logged in `registers/trial_ledger.csv`, and the statistics account for all of them.
5. Failed experiments are published with the same detail as successes.

## Reproduce

Requires Python 3.12 or newer (the project runs on CPython 3.13). On macOS: `brew install python@3.13`, or install [uv](https://docs.astral.sh/uv/), which `make setup` uses if present. Dependencies are pinned in `requirements.txt`; pins are limited to releases at least 14 days old.

```
make setup
make test
make phase0
```

`make phase0` also needs the git-ignored `sources/prior_ai/` folder (the audited prior AI package).

(Targets are added as each phase is built.)

## Get involved

Read [CONTRIBUTING.md](CONTRIBUTING.md) first. Useful skills: Python, statistics, classical cryptography, historical newspaper and document research, forensic linguistics, document examination. You do not need a badge or a degree. You do need to follow the rules.

## Prior work

This project builds on, and will test, the work of Donald and Bettye Harden (Z408, 1969); David Oranchak, Sam Blake and Jarl Van Eycke (Z340, 2020; [arXiv:2403.17350](https://arxiv.org/abs/2403.17350)); and public 2026 projects including [winchxyz/zodiac-z13-z32](https://github.com/winchxyz/zodiac-z13-z32) and [nibzard/zodiac](https://github.com/nibzard/zodiac).

## License

Code: MIT ([LICENSE](LICENSE)). Writing, reports and data tables: CC BY 4.0 ([LICENSE-DOCS.md](LICENSE-DOCS.md)). Third-party images and transcriptions keep their own terms; see `sources/SOURCES.md`.
