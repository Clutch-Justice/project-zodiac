# Source Gaps

Sources the project needs but has not located or verified.

| ID | Needed for | Gap | Status (2026-12-10) |
|---|---|---|---|
| G-001 | Phase 1 | Original or archival scans of the Z13 letter (April 20, 1970) and the Z32 letter (June 26, 1970), with origin, URL/archive and retrieval date. Update 2026-12-10: the PI supplied `sources/Z32-highres.jpeg`, a 600 dpi scan of a photograph of the full Z32 letter (rights: public domain per PI); its origin and retrieval date are still unrecorded. Z13 still exists here only as a 450x28 px redraw. | Partly addressed (Z32); open (Z13, provenance of all three) |
| G-002 | Phase 1 / 3 | The July 26, 1970 letter whose postscript mentions "Radians" and "inches" (cited in CLAUDE.md). Not present in `sources/`. | Open |
| G-003 | Phase 1 (verify), Phase 2 (use) | **Z408 and Z340 ciphertexts and answer keys need a cited published source.** The versions in the prior AI package are described only as "copied from published JSON", with no publication named; Phase 0 showed only that they are internally consistent (key applied to ciphertext gives the stated plaintext). Needed: (a) a named publication for each ciphertext transcription, (b) a named publication for each key, (c) the published description of the Z340 transposition. Candidate sources to retrieve and cite (none yet retrieved or read in this project): D. Oranchak, S. Blake and J. Van Eycke, arXiv:2403.17350 (2024), and David Oranchak's published Z408/Z340 transcriptions. Until verified, no Phase 2 result may rest on the prior package's keys. Phase 1 task P1-T01. | Open |
| G-004 | Phase 4 | A licensed, documented, pre-1970-appropriate English corpus for the primary language-model score. The prior package used TextBlob's bundled `en-spelling.txt` (sha256 eade9155...a332), whose provenance, date range and licence are undocumented. | Open |
| G-005 | Phase 0 (closed as limitation) | The numpy version used for the prior AI run is unknown. Its seeded streams reproduced exactly under numpy 2.0.2, so this did not block the audit. | Recorded |
