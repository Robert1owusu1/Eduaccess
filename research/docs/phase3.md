# Phase 3: personalisation, in simple words

**Status: the real experiment was run on 24 December 2026 (Kaggle, Tesla T4, 8.1 hours, commit `faf2a33`). Results are below.**

## What it does

We do not retrain all of Whisper. We add a small set of new numbers beside it and train only those. This is called
**LoRA**, and one trained add-on is called an **adapter**.

| System | What is trained |
|---|---|
| A | nothing |
| B | an adapter on the *other* seven speakers. There are eight versions, one for each speaker left out |
| C | an adapter on the test speaker's own recordings, starting from A |
| D | the same as C, but starting from that speaker's version of B |

**C against A** shows whether personalising helps (RQ2). **D against C** shows whether starting from other dysarthric
speakers helps (RQ3).

## How the test stays fair

1. Every candidate is trained and scored on **validation** recordings.
2. The best settings are chosen and written to `chosen.json`. If a later run would choose differently, it stops.
3. Only then are the **test** recordings used, with the same recordings and settings for all four systems.

- B's settings are chosen without the held-out speaker, so that speaker has no influence on B at all.
- C and D each use one setting for all speakers, because one person's validation set is small (F01 has only 28 clips).
- Before any training, the code checks again that no test phrase and no wrong speaker is in the training data.

An **epoch** is one pass through the training recordings. Too few and the model learns little; too many and it memorises.
We try up to 5 epochs for B and 10 for C and D, with two learning rates (how big each learning step is).

## Reading the results

- `results.csv`: WER and CER for each system and speaker, then the average.
- `differences.csv`: the paired differences. Below zero means fewer errors. The verdict is "fewer errors" or
  "more errors" only if the whole 95% interval is on one side of zero. Otherwise it is "not clear".
- `predictions.csv`: every reference and prediction, with flags.
- There are many comparisons, so one or two could look clear by chance. Look at the overall pattern.
- If personalisation does not help a speaker, or makes things worse, that is reported like any other result.

## Limits

- Speaker diagnoses are still unconfirmed. "average without X" shows how much each speaker changes the average.
- The training speakers for B include the speaker with ALS, if that person is in the data.

## Results

WER for each system, and the paired change from A to C in percentage points. Below zero means fewer errors.

| Speaker | A | B | C | D | C minus A, 95% interval | Verdict |
|---|---|---|---|---|---|---|
| F01 | 90.5% | 93.7% | 61.9% | 65.1% | -28.6 (-54.5 to -15.5) | fewer errors |
| F03 | 39.0% | 37.0% | 29.8% | 31.9% | -9.2 (-16.4 to -2.8) | fewer errors |
| F04 | 23.2% | 12.3% | 11.8% | 14.1% | -11.4 (-20.4 to -4.8) | fewer errors |
| M01 | 88.2% | 69.0% | 41.2% | 54.0% | -47.1 (-63.9 to -33.1) | fewer errors |
| M02 | 75.1% | 74.6% | 56.0% | 52.8% | -19.2 (-31.7 to -8.3) | fewer errors |
| M03 | 8.4% | 14.3% | 10.3% | 13.3% | +2.0 (-3.1 to +7.1) | not clear |
| M04 | 142.9% | 80.8% | 58.0% | 66.7% | -84.9 (-213.6 to -30.5) | fewer errors |
| M05 | 53.4% | 46.6% | 32.5% | 38.0% | -20.9 (-34.1 to -8.7) | fewer errors |
| Average of speakers | 65.1% | 53.5% | 37.7% | 42.0% | -27.4 (-47.9 to -17.8) | fewer errors |

Scores were recalculated separately with `jiwer` and match. No test phrase, and no wrong speaker, is in any training record.

- **RQ2, does personalising help? Yes, for seven of the eight speakers.** On average C makes 27.4 points fewer errors than A.
- **M03 did not benefit.** The general system already understood M03 well (8.4%), and the small rise is not clear.
- **RQ3, does starting from other dysarthric speakers help? No.** D has +4.3 points more errors than C on average
  (+0.4 to +8.3). It is clearly worse for M01 and M04 and not clear for the other six. The average result is
  weak: without M01, M04 or M05 it is no longer clear.
- **Shared training alone (B) still helps a little:** -11.6 points against A (-31.0 to -2.5).
- **Recordings written exactly right:** A 206, B 213, C 302, D 263, out of 635.
- **The M04 "pitting" recording** (see Phase 2) makes A look worse than it usually is. Without it the averages are 59.4% for A
  and 37.7% for C, so the improvement does not depend on it.
- C is much better but still far from perfect: about 38 errors for every 100 words on average.

Chosen on validation: C learning rate 0.001, epoch 4; D learning rate 0.0003, epoch 6. C's rate was the highest one tried, so a
higher one might do better. It was not tried afterwards, because the test results had already been seen.
