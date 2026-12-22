# The two unsolved Zodiac ciphers: what a careful computer analysis can and cannot say

*Plain-language summary of Project Zodiac. Generated from the project's result files; every number links to its source in `reports/claims_ledger.csv`. Each statement is labelled: DOCUMENTED FACT (from the historical record), OBSERVATION (output of a logged computer run), ASSUMPTION, HYPOTHESIS, or CONCLUSION (what we infer).*

## The short answer

**CONCLUSION.** Neither cipher can be read with the evidence available. Both are classified **INSUFFICIENT EVIDENCE**, the lowest of five levels. This is not a failure to try: the project shows that these two messages are too short for the methods tested to tell a real hidden message from random symbols.

## What the ciphers are

**DOCUMENTED FACT.** Two short ciphers were mailed in {D-1} as part of the Zodiac correspondence. Z13 has {P1-1} symbols. Z32 has {P1-3} symbols, and accompanied a letter containing a threat and a map.{D-2!} Two longer Zodiac ciphers, Z408 and Z340, have published decryptions.

This project studied only the ciphers' structure. It did not try to work out any place from the map, and it does not identify, accuse or point toward any person.

## How the work was done

The work ran in stages, each recorded in a public code repository so anyone can re-run it. The analysis code was written and run by an AI system (Claude Code) under the direction of the principal investigator, and every result was checked against the rules written in advance.

1. **Reading the symbols.** We built machine-readable copies of both ciphers from the best available images. Where a symbol's reading is disputed, every defensible reading was kept and tested ({P1-5} readings of Z13, {P1-6} of Z32).
2. **Testing the method on known answers.** We hid the answers to the two longer ciphers and ran our method on short pieces of them, the same length as Z13 and Z32.
3. **Working out the theoretical limits.** We calculated how many different sensible messages a cipher this short could hide.
4. **Writing the rules down first.** Before running anything on Z13 or Z32, we published exactly what we would test and what result would count as a real signal.
5. **Running the tests**, alongside thousands of decoys: random symbols, and real English enciphered the same way, given the same effort.
6. **Checking published claims** of solutions with the same method.
7. **Independent review.** A separate review tried to break every result, and a fresh copy of the project re-ran everything with new random settings.

## What we found

**OBSERVATION.** On short pieces of the two ciphers with known answers, the method recovered the correct message exactly in {P2-4} of {P2-3} pieces of Z13's length and {P2-6} of {P2-5} pieces of Z32's length. In most cases it found a wrong message that scored at least as well as the true one ({P2-7} and {P2-8} of pieces). At these lengths, wrong but fluent answers are easy to find.

**CONCLUSION.** The theory agrees. Z32 should allow many sensible readings under every method family tested. Z13 is at the edge: only an unusually predictable message could be the single possible answer.

**OBSERVATION.** Neither cipher met the pre-written rule for a statistically promising result (Z13: {P5-1}; Z32: {P5-2}). Once adjusted for how many tests were run, the smallest probability that a result this good arises by chance was {P5-4} for Z13 and {P5-6} for Z32. A promising result needed a figure below {P5-23}.

**OBSERVATION.** Real English enciphered the same way passed the same tests in at most {P8-7} of trials at Z13's length and {P8-8} at Z32's length. So a "no" from these tests says nothing about whether a real message is hidden: the tests could hardly ever say "yes".

**OBSERVATION.** For each cipher the method produced many different readable-looking messages: up to {P5-16} for Z13 and up to {P5-18} for Z32 in a single setting. A method that fits many readable messages has not found the message.

**OBSERVATION.** A later letter refers to "Radians" and inches.{D-3!} We tested whether Z32 could contain those words, or digits, using the same safeguards. Before touching Z32, we checked whether the method could detect such words in test messages whose answer we knew. It could not: {A4-2} of the three versions passed that check, so these tests were not run on Z32. For the "inches" version this is a weak finding: its test messages came from only {A4-4} separate passages of real text, too few to rule out that the method would work.

**OBSERVATION.** We audited {P7-1} published solution claims. {P7-2} were invalid (they conflict with the cipher's own pattern of repeated symbols, or need steps their sources do not state). {P7-3} fits the cipher but is one of many messages that fit equally well. {P7-4} were supported.

**OBSERVATION.** The independent review raised {P8-1} issues, all of them confirmed; the corrections are recorded with dates, and none changed either classification. The fresh re-run reached the same decisions in every test ({P8-4} changed).

## What this does not show

- It does not show that Z13 or Z32 is meaningless, a hoax, or impossible to read.
- It does not rule out any particular message, method or language. It shows that the tested methods cannot single out a message at these lengths.
- The reviews were run by separate AI agents, not by independent human experts.

## The five levels, and what would change ours

From lowest to highest: INSUFFICIENT EVIDENCE, COMPATIBLE BUT NONUNIQUE, STATISTICALLY PROMISING, INDEPENDENTLY CORROBORATED, DEMONSTRABLY SOLVED.

**CONCLUSION.** Moving either cipher up one level would need new information, not more computing:

- more ciphertext known to use the same key;
- a constraint on the message from an independent historical source, tested only after showing the method could detect it;
- for Z13, better images of the original to settle which symbols repeat.
