# Phase 3: personalisation, in simple words

**Status: the code is ready and tested. The real training has not been run, so there are no results yet.**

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
