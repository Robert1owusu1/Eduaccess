# Phase 2: the baseline, in simple words

**Status: the code is ready and tested. The real baseline has not been run, so there are no results yet.**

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
