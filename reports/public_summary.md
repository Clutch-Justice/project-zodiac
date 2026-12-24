# The two unsolved Zodiac ciphers: what a careful computer analysis can and cannot say

*Plain-language summary of Project Zodiac, generated from the project's result files; every number is traced in `reports/claims_ledger.csv`. Each paragraph is labelled DOCUMENTED FACT, OBSERVATION (a logged computer run or the project's own record), ASSUMPTION, HYPOTHESIS or CONCLUSION.*

## The short answer

**CONCLUSION.** Neither cipher can be read with the evidence available. Both are classified **INSUFFICIENT EVIDENCE**, the lowest of five levels. Both messages are too short for the methods tested to tell a real hidden message from random symbols.

## What the ciphers are

**DOCUMENTED FACT.** Two short ciphers were mailed in 1970 as part of the Zodiac correspondence. Z13 has 13 symbols. Z32 has 32 symbols, and accompanied a letter containing a threat and a map. Two longer Zodiac ciphers, Z408 and Z340, have published decryptions.

**OBSERVATION.** This project studied only the ciphers' structure. It did not try to work out any place from the map, and it does not identify or accuse any person.

## How the work was done

**OBSERVATION.** The work ran in stages, each recorded in a code repository so that it can be re-run. An AI system (Claude Code) wrote and ran the analysis code under the principal investigator's direction. The main tests followed rules written down in advance. A few later additions were written after results were known, and the technical report marks each one. The stages were:

1. **Reading the symbols.** We built machine-readable copies of both ciphers from the best available images, keeping every defensible reading of a disputed symbol (4 readings of Z13, 4 of Z32).
2. **Testing the method on known answers.** We hid the answers to the two longer ciphers and ran our method on short pieces of them, the same length as Z13 and Z32.
3. **Working out the theoretical limits.** We calculated how many sensible messages a cipher this short could hide.
4. **Writing the rules down first.** Before running anything on Z13 or Z32, we committed exactly what we would test and what result would count as a real signal.
5. **Running the tests**, alongside thousands of decoys: random symbols, and real English enciphered the same way, given the same effort.
6. **Checking published claims** of solutions against the same rules.
7. **Review.** Separate AI reviews tried to break the results, and a fresh copy re-ran the work up to the claims check with new random settings. Later corrections have not been re-run that way.

## What we found

**OBSERVATION.** On short pieces of the longer cipher Z408, with the answer hidden, the method recovered the correct message exactly in 0% of 378 pieces of Z13's length and 0% of 359 pieces of Z32's length. It did no better on Z340. Those pieces overlap heavily: only 30 and 12 are fully separate, so the true success rate could be as high as 11.6% and 26.5%. In nearly every case (99.5% and 100%) the method found a wrong message that scored at least as well as the true one.

**CONCLUSION.** At these lengths, wrong but fluent answers are easy to find. The theory agrees: Z32 should allow many sensible readings under every method family tested, while for Z13 only an unusually predictable message could be the single possible answer. Part of that calculation uses a rule added after a first run.

**OBSERVATION.** Neither cipher met the pre-written rule for a statistically promising result (Z13: no; Z32: no). Adjusted for how many tests were run, the smallest probability that a result this good arises by chance was 0.378 for Z13 and 1 for Z32; a promising result needed a figure below 0.001. These figures shift with the method's random starting point (Z13's unadjusted figure ranged from 0.00681 to 0.014), but never enough to change the answer.

**OBSERVATION.** These tests could hardly ever say "yes". When they were first run, real English enciphered the same way passed in at most 23 of 16000 trials at Z13's length and 8 of 10000 at Z32's. More tests have been added since, and the adjustment for them now puts a pass out of reach for any message at all: 0 and 0 of those trials pass.

**CONCLUSION.** So a "no" from these tests says nothing about whether a real message is hidden.

**OBSERVATION.** For each cipher the method produced many different readable-looking messages: up to 40 for Z13 and up to 17 for Z32 in a single setting. One Z13 setting produced only 1; that was noticed afterwards and passed no test. A method that fits many readable messages has not found the message.

**OBSERVATION.** A later letter mentions inches and "Radians". We tested whether Z32 could contain those words, or digits. First we checked whether the method could detect such words in test messages whose answer we knew. It could not: 0 of the 3 versions passed that check, so these tests were not run on Z32. For the "inches" version this is a weak finding: its test messages came from only 5 separate passages of real text.

**OBSERVATION.** We examined 8 published claims of a solution. 7 were invalid: 2 could not be run from their sources, 1 needs a step its source does not state, 2 give a message of the wrong length, and 2 conflict with the cipher's own pattern of repeated symbols. 1 fits one reading of its cipher but is one of many messages that fit equally well. 0 were supported. These claims are a sample, not a complete list.

**OBSERVATION.** The first review raised 16 issues, all confirmed: 5 were corrected, and the rest, including the tests' lack of power, could only be disclosed. A second review, of these reports, raised 14 more, mostly about wording; they are corrected here. None changed either classification. The second review asked whether the rule that separates the lowest levels follows the plan made in advance. The principal investigator kept that rule, with the results already known. The fresh re-run reached the same decisions in every test it covered (0 changed).

## What this does not show

**CONCLUSION.** These limits apply:

- It does not show that Z13 or Z32 is meaningless, a hoax, or impossible to read.
- It does not rule out any particular message, method or language.
- The reviews were run by AI agents working from the same material, not by independent human experts.

## The five levels, and what would change ours

**DOCUMENTED FACT (the project's scale).** From lowest to highest: INSUFFICIENT EVIDENCE, COMPATIBLE BUT NONUNIQUE, STATISTICALLY PROMISING, INDEPENDENTLY CORROBORATED, DEMONSTRABLY SOLVED.

**CONCLUSION.** More computing alone would not move either cipher up. The tests could be reopened by running more decoys (at least 27000 of each kind for Z13 and 14000 for Z32), but real English almost never passed them even before. A real change would need new information:

- more ciphertext known to use the same key;
- a constraint on the message from an independent historical source, tested only after showing the method could detect it;
- for Z13, better images of the original to settle which symbols repeat.
