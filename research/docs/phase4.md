# Phase 4: how much speech is needed? In simple words

**Status: the code is ready and tested. The real experiment has not been run, so there are no results yet.**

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
