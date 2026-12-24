# The two unsolved Zodiac ciphers: what a careful computer analysis can and cannot say

*Plain-language summary of Project Zodiac, generated from the project's result files; every number is traced in `reports/claims_ledger.csv`. Each paragraph is labelled DOCUMENTED FACT, OBSERVATION (a logged computer run or the project's own record), ASSUMPTION, HYPOTHESIS or CONCLUSION.*

## The short answer

**CONCLUSION.** Neither cipher can be read with the evidence available. Both are classified **INSUFFICIENT EVIDENCE**, the lowest of five levels. Both messages are too short for the methods tested to tell a real hidden message from random symbols.

## What the ciphers are

**DOCUMENTED FACT.** Two short ciphers were mailed in {D-1} as part of the Zodiac correspondence. Z13 has {P1-1} symbols. Z32 has {P1-3} symbols, and accompanied a letter containing a threat and a map.{D-2!} Two longer Zodiac ciphers, Z408 and Z340, have published decryptions.

**OBSERVATION.** This project studied only the ciphers' structure. It did not try to work out any place from the map, and it does not identify or accuse any person.

## How the work was done

**OBSERVATION.** The work ran in stages, each recorded in a code repository so that it can be re-run. An AI system (Claude Code) wrote and ran the analysis code under the principal investigator's direction. The main tests followed rules written down in advance. A few later additions were written after results were known, and the technical report marks each one. The stages were:

1. **Reading the symbols.** We built machine-readable copies of both ciphers from the best available images, keeping every defensible reading of a disputed symbol ({P1-5} readings of Z13, {P1-6} of Z32).
2. **Testing the method on known answers.** We hid the answers to the two longer ciphers and ran our method on short pieces of them, the same length as Z13 and Z32.
3. **Working out the theoretical limits.** We calculated how many sensible messages a cipher this short could hide.
4. **Writing the rules down first.** Before running anything on Z13 or Z32, we committed exactly what we would test and what result would count as a real signal.
5. **Running the tests**, alongside thousands of decoys: random symbols, and real English enciphered the same way, given the same effort.
6. **Checking published claims** of solutions against the same rules.
7. **Review.** Separate AI reviews tried to break the results, and a fresh copy re-ran the work up to the claims check with new random settings. Later corrections have not been re-run that way.

## What we found

**OBSERVATION.** On short pieces of the longer cipher Z408, with the answer hidden, the method recovered the correct message exactly in {P2-4} of {P2-3} pieces of Z13's length and {P2-6} of {P2-5} pieces of Z32's length. It did no better on Z340. Those pieces overlap heavily: only {P2-11} and {P2-12} are fully separate, so the true success rate could be as high as {P2-13} and {P2-14}. In nearly every case ({P2-7} and {P2-8}) the method found a wrong message that scored at least as well as the true one.

**CONCLUSION.** At these lengths, wrong but fluent answers are easy to find. The theory agrees: Z32 should allow many sensible readings under every method family tested, while for Z13 only an unusually predictable message could be the single possible answer. Part of that calculation uses a rule added after a first run.

**OBSERVATION.** Neither cipher met the pre-written rule for a statistically promising result (Z13: {P5-1}; Z32: {P5-2}). Adjusted for how many tests were run, the smallest probability that a result this good arises by chance was {P5-4} for Z13 and {P5-6} for Z32; a promising result needed a figure below {P5-23}. These figures shift with the method's random starting point (Z13's unadjusted figure ranged from {P5-44} to {P5-3}), but never enough to change the answer.

**OBSERVATION.** These tests could hardly ever say "yes". When they were first run, real English enciphered the same way passed in at most {P5-31} of {P5-28} trials at Z13's length and {P5-33} of {P5-29} at Z32's. More tests have been added since, and the adjustment for them now puts a pass out of reach for any message at all: {P5-36} and {P5-37} of those trials pass.

**CONCLUSION.** So a "no" from these tests says nothing about whether a real message is hidden.

**OBSERVATION.** For each cipher the method produced many different readable-looking messages: up to {P5-16} for Z13 and up to {P5-18} for Z32 in a single setting. One Z13 setting produced only {P5-15}; that was noticed afterwards and passed no test. A method that fits many readable messages has not found the message.

**OBSERVATION.** A later letter mentions inches and "Radians".{D-3!} We tested whether Z32 could contain those words, or digits. First we checked whether the method could detect such words in test messages whose answer we knew. It could not: {A4-2} of the {A4-14} versions passed that check, so these tests were not run on Z32. For the "inches" version this is a weak finding: its test messages came from only {A4-4} separate passages of real text.

**OBSERVATION.** We examined {P7-1} published claims of a solution. {P7-2} were invalid: {P7-5} could not be run from their sources, {P7-8} needs a step its source does not state, {P7-6} give a message of the wrong length, and {P7-7} conflict with the cipher's own pattern of repeated symbols. {P7-3} fits one reading of its cipher but is one of many messages that fit equally well. {P7-4} were supported. These claims are a sample, not a complete list.

**OBSERVATION.** The first review raised {P8-1} issues, all confirmed: {P8-9} were corrected, and the rest, including the tests' lack of power, could only be disclosed. A second review, of these reports, raised {R2-1} more, mostly about wording; they are corrected here. None changed either classification. The second review asked whether the rule that separates the lowest levels follows the plan made in advance. The principal investigator kept that rule, with the results already known. The fresh re-run reached the same decisions in every test it covered ({P8-4} changed).

## What this does not show

**CONCLUSION.** These limits apply:

- It does not show that Z13 or Z32 is meaningless, a hoax, or impossible to read.
- It does not rule out any particular message, method or language.
- The reviews were run by AI agents working from the same material, not by independent human experts.

## The five levels, and what would change ours

**DOCUMENTED FACT (the project's scale).** From lowest to highest: INSUFFICIENT EVIDENCE, COMPATIBLE BUT NONUNIQUE, STATISTICALLY PROMISING, INDEPENDENTLY CORROBORATED, DEMONSTRABLY SOLVED.

**CONCLUSION.** More computing alone would not move either cipher up. The tests could be reopened by running more decoys (at least {P5-26} of each kind for Z13 and {P5-27} for Z32), but real English almost never passed them even before. A real change would need new information:

- more ciphertext known to use the same key;
- a constraint on the message from an independent historical source, tested only after showing the method could detect it;
- for Z13, better images of the original to settle which symbols repeat.
