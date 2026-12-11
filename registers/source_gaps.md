# Source Gaps

Sources the project needs but has not located or verified.

| ID | Needed for | Gap | Status (2026-12-10) |
|---|---|---|---|
| G-001 | Phase 1 | Original or archival scans of the Z13 letter (April 20, 1970) and the Z32 letter (June 26, 1970). The two images in `sources/` are low-resolution redraws (Z13 450x28 px; Z32 1000x138 px) with no recorded origin, URL or retrieval date. | Open |
| G-002 | Phase 1 / 3 | The July 26, 1970 letter whose postscript mentions "Radians" and "inches" (cited in CLAUDE.md). Not present in `sources/`. | Open |
| G-003 | Phase 2 | A cited published transcription and key for Z408 and for Z340, plus the published description of the Z340 transposition. The prior AI package says its versions were "copied from published JSON" with no source named. arXiv:2403.17350 is cited in README.md but has not been retrieved or read in this project. | Open |
| G-004 | Phase 4 | A licensed, documented, pre-1970-appropriate English corpus for the primary language-model score. The prior package used TextBlob's bundled `en-spelling.txt` (sha256 eade9155...a332), whose provenance, date range and licence are undocumented. | Open |
| G-005 | Phase 0 (closed as limitation) | The numpy version used for the prior AI run is unknown. Its seeded streams reproduced exactly under numpy 2.0.2, so this did not block the audit. | Recorded |
