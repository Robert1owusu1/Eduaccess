# Phase 2: the baseline, in simple words

**Status: the real baseline was run on 24 December 2026 (Kaggle, Tesla T4, commit `c936b73`). Results are below.**

## What it does

System A is Whisper exactly as released. We play it every test recording and compare its text with what the speaker was
asked to read. Later systems must beat this score on the same recordings.

- **WER** (word error rate): wrong, missing and extra words, divided by the number of words read. 0% is perfect. It can go
  above 100% if the model invents many words.
- **CER** (character error rate): the same idea for letters. "farm" heard as "fun" is one full word error, but only some
  letters are wrong.
- **95% confidence interval:** we repeat the scoring 10,000 times, each time picking a random mix of test phrases. A wide
  interval means "we are not sure". We pick phrases, not recordings, because repeats of one phrase are alike.
- **Average of speakers:** every speaker counts equally, however much they recorded.
- **"Average without X":** the average with one speaker left out. It is there because the ALS speaker is not yet known.

## Suspicious output

Whisper sometimes repeats or invents words. These are flagged in the CSV and still count in the scores:

| Flag | Meaning |
|---|---|
| `flag_repeated` | the same words three or more times in a row |
| `flag_extra_words` | at least three more words than the speaker read |
| `flag_empty` | no words at all |
| `flag_hit_length_limit` | the model kept writing until it was stopped |

## Reading the results

- Many test items are single words. "knee" and "me" sound alike and there is no sentence to help, so errors are expected.
- Words that sound the same but are spelled differently ("meat", "meet") count as errors for every system.
- The settings were fixed before testing. The test set was not used to choose anything.

## Results: system A, Whisper small, no adaptation

| Speaker | Recordings | WER | 95% interval | CER |
|---|---|---|---|---|
| F01 | 22 | 90.5% | 77.2% to 109.8% | 64.2% |
| F03 | 113 | 39.0% | 30.1% to 50.7% | 24.4% |
| F04 | 92 | 23.2% | 15.0% to 34.9% | 9.6% |
| M01 | 75 | 88.2% | 71.3% to 109.7% | 57.0% |
| M02 | 78 | 75.1% | 62.1% to 91.6% | 49.4% |
| M03 | 82 | 8.4% | 3.7% to 14.8% | 2.8% |
| M04 | 76 | 142.9% | 86.9% to 274.2% | 81.0% |
| M05 | 97 | 53.4% | 41.0% to 68.8% | 65.1% |
| Average of speakers | 635 | 65.1% | 54.6% to 86.2% | 44.2% |

The scores were recalculated separately with `jiwer` and match. The test recordings match the saved split exactly.

- **Speakers differ a lot**, from 8.4% (M03) to 142.9% (M04).
- **M04's score depends heavily on one recording.** For "pitting" the model wrote "P-p-p-p..." until it was stopped, which
  counts as 100 errors for one word. Without that recording M04 would be 97.7% and the average 59.4%. This is only an
  explanation: the recording stays in the official score.
- **Single words are harder than longer phrases** for every speaker. They are 485 of the 635 test recordings.
- **206 of 635 recordings (32%) were written exactly right.**
- **F01 has only 22 test recordings**, so that score is less certain.
- **The microphone is not the same for everyone.** Most M05 recordings use the head microphone and nearly all others the
  array microphone, so part of the difference between speakers may come from the microphone.
- Speaker diagnoses are still unconfirmed, so no average for cerebral palsy only can be reported yet.
