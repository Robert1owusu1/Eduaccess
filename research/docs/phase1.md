# Phase 1: data check, in simple words

No speech recognition has been run yet. This phase only prepares fair data.

## What the code does

1. **Reads the file names.** `M04_2_arrayMic_0137.wav` = speaker M04, session 2, array microphone, utterance 137.
   All 16,552 names were read correctly.
2. **Opens every audio file** and marks broken ones: shorter than 0.4 s, longer than 30 s (Whisper's limit), or silent.
3. **Keeps one file per utterance.** Two microphones recorded most utterances at the same time. Counting both would count
   the same speech twice. The array microphone is preferred, because the TORGO website reports more interference on the
   head microphone. If the preferred file is broken or missing, the other is used.
4. **Splits by phrase.** Each phrase is for training, validation or testing, for every speaker.

## Why split by phrase?

If the model trains on M01 saying "yes" and is tested on M02 saying "yes", it may do well because it has learned the
sentence list, not because it understands the speaker. Keeping test phrases unseen makes the test honest.

- **Training** phrases teach the model. **Validation** phrases help us choose settings. **Test** phrases are used once.
- "Eight" and "8" count as the same phrase. Nearly identical and cut-off sentences are kept on the same side.
- Single words inside a sentence are allowed: "yes" may be tested although a training sentence contains the word.

## Results (dysarthric speakers)

Minutes are file lengths, so they include silence. From `splits/torgo_v1/summary.csv`.

| Speaker | Severity | Utterances | Minutes | Train clips (min) | Validation clips | Test clips | Test words |
|---|---|---|---|---|---|---|---|
| F01 | severe | 118 | 4.9 | 68 (2.7) | 28 | 22 | 63 |
| F03 | moderate | 546 | 24.3 | 335 (14.3) | 98 | 113 | 295 |
| F04 | mild | 430 | 22.5 | 257 (13.4) | 81 | 92 | 220 |
| M01 | severe | 372 | 24.7 | 227 (14.7) | 70 | 75 | 187 |
| M02 | severe | 388 | 22.5 | 236 (13.6) | 74 | 78 | 193 |
| M03 | mild | 406 | 22.9 | 243 (13.7) | 81 | 82 | 203 |
| M04 | severe | 391 | 26.3 | 228 (14.4) | 87 | 76 | 219 |
| M05 | moderate-severe | 469 | 36.6 | 281 (21.4) | 91 | 97 | 234 |

959 phrases in total: 575 train, 190 validation, 194 test. Ten files are broken; seven had a good copy from the other
microphone, so three utterances were lost (`unusable_files.csv`).

## Limits to report in the thesis

- **Diagnoses are unconfirmed.** The TORGO paper says one recruited person had ALS and the others cerebral palsy, but
  gives no speaker code. See `metadata/torgo_speakers.yaml`. A cerebral-palsy-only result cannot be claimed yet.
- **Ages.** The paper gives a range of 16 to 50. PT11 covers adults, and no age per speaker was found.
- **F01 has very little speech.** Only 22 test clips, so F01's results will be very uncertain.
- **M05 is mostly head microphone** (353 of 469 utterances); the others are almost all array microphone.
  Differences between M05 and other speakers may partly come from the microphone.
