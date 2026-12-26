# Phase 4: how much speech is needed? In simple words

**Status: the real experiment was finished on 25 December 2026 (Kaggle, Tesla T4, 9.3 hours, commit `20285f4`). Results are below.**

## What it does

Recording is tiring for someone with dysarthria, so we want to know the smallest amount that is worth it (RQ4). We
personalise each speaker's model with about 1, 2, 5 and 10 minutes of their speech, and then with all of it.

- **Nested amounts.** The 2-minute set contains the whole 1-minute set, and so on. Each step only *adds* speech.
- **Three random orders.** One minute is only 10 to 29 recordings, so one lucky choice could decide the result.
  We repeat with three different orders and score them together. That makes 180 small training runs. Set `orders: 1`
  in the config for 60 runs, if GPU time is short.
- **Zero minutes** is system A for the C curve, and system B for the D curve. **All minutes** is Phase 3's result.
- **Enough learning steps.** A very small set is repeated until each epoch has at least 10 learning steps. Otherwise
  one minute would look worse than it really is, only because the model had hardly started learning.
- **Fair choices.** The learning rate comes from Phase 3. The number of epochs is chosen for each amount on validation
  recordings. The test recordings are the same as in Phases 2 and 3.

## Reading the results

- `wer_by_minutes.png`: one panel per speaker. A curve that goes down and then flattens means extra speech stops helping.
- `curves.csv`: every point with its interval and its change from the general model. The smallest amount marked
  "fewer errors" is the first one with a clear benefit for that speaker.
- The average uses only speakers who have every amount, so every point describes the same people.

## Limits

- Minutes are file lengths and include silence. The real speaking time is shorter.
- F01 has only 2.7 minutes for training, so F01 stops after 2 minutes and is not in the average.
- "All" is a different amount for each speaker (2.7 to 21.4 minutes).
- The interval covers which phrases were tested. The three orders are pooled, so it does not fully show how much the
  result depends on which recordings were chosen for training.
- Training and test phrases are different but similar in style. Everyday conversation would be harder.

## Results

WER for system C (personalised, starting from the general model):

| Speaker | 0 (A) | 1 min | 2 min | 5 min | 10 min | All | First clear benefit |
|---|---|---|---|---|---|---|---|
| F01 | 90.5% | 65.1% | 65.1% | - | - | 61.9% | 1 minute |
| F03 | 39.0% | 36.0% | 33.6% | 29.3% | 30.3% | 29.8% | 2 minutes |
| F04 | 23.2% | 20.9% | 18.3% | 14.8% | 15.3% | 11.8% | 5 minutes |
| M01 | 88.2% | 71.1% | 62.0% | 49.4% | 46.9% | 41.2% | 1 minute |
| M02 | 75.1% | 69.1% | 57.7% | 53.9% | 55.3% | 56.0% | 2 minutes |
| M03 | 8.4% | 15.4% | 12.0% | 10.2% | 10.2% | 10.3% | never |
| M04 | 142.9% | 81.9% | 72.3% | 70.9% | 61.8% | 58.0% | 1 minute |
| M05 | 53.4% | 46.2% | 43.9% | 38.3% | 38.2% | 32.5% | 5 minutes |
| Average of 7 | 61.5% | 48.7% | 42.8% | 38.1% | 36.8% | 34.2% | 1 minute |

![Error rate against minutes of speech](phase4_wer_by_minutes.png)

"First clear benefit" is the smallest amount whose whole 95% interval shows fewer errors than A. All 60 points were recalculated
separately with `jiwer` and match. No test phrase and no other speaker is in any of the 180 training records.

- **RQ4: about 5 minutes is a good target.** Every speaker who benefits, and has that much speech, shows a clear benefit by then.
  At 5 minutes the average has 86% of the improvement that all the speech gives (23.3 of 27.2 points).
- **Some speakers need less:** one minute was enough for F01, M01 and M04, and two minutes for F03 and M02.
- **More speech can still help, but slowly.** From 5 minutes to all (15 on average): -3.9 points (-6.4 to -1.5). M04 gained most (-12.9).
- **M03 never benefited, and one minute made M03 worse** (8.4% to 15.4%). A system should keep the general model for someone
  it already understands well.
- **RQ3 again:** with 5 minutes or more, D is worse than C on average (5 minutes: +3.6 points, +1.1 to +6.2). With 1 minute D is
  slightly better (-2.6, -5.6 to -0.1), so shared training may help only when there is very little speech.
- **One extreme point:** D for F01 at 1 minute is 174%, because in one of the three orders the model repeated "father's" and one
  recording got 199 word errors. It stays in the scores.

The comparisons between amounts, and between C and D at each amount, were calculated after seeing the curves, so treat them as
a guide and not as a planned test. With one minute, results also depended on which recordings were used: M03 ranged from 9.9% to 20.7%.
