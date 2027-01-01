# The front-end: speak and compare

The screens are in `web/` on the `main` branch. The speech engine is `pt11/server.py`. Both run on your own computer.

**Terminal 1**, in `research/`:

    .venv/bin/python -m pt11.server            # Whisper small and the finished Phase 3 models
    .venv/bin/python -m pt11.server --quick    # practice mode, a tiny model, NOT real results

On a computer with little memory, start it with a limit, so that it cannot freeze everything else:

    systemd-run --user --scope -p MemoryMax=1700M -p MemorySwapMax=500M .venv/bin/python -m pt11.server

**Terminal 2**, in `web/`:

    npm install && npm run build
    npx next start -p 3217

On Windows, use `.venv\Scripts\python` instead of `.venv/bin/python`.

Then open http://localhost:3217 and choose **Talk**, **Try it** or **Recordings** in the menu.

| Screen | What it does |
|---|---|
| Talk | Speak, correct the words, then show them large or have them read aloud. For using the system, not for studying it |
| Try it | Record or open a sound, and see what the general and the personalised system write |
| Recordings | Play a test recording and compare systems A to D |
| Results | Errors for each speaker, with the 95% range, and the effect of more speech. Works without the engine, also on the public website |

- **Recordings shows real results** once `runs/phase3` from Kaggle is copied into `research/runs/`.
- **Results shows published scores only.** After a new real run, copy them with `python scripts/publish_results.py`, then build again.
- **Recordings is quick**, because it shows saved results. Try it loads the model on first use. On the project
  laptop (4 GB memory, no GPU) the engine took 2 minutes to start, the first recording 4 minutes and the next one 3.
- **Files that stay out of git:** the eight chosen models go in `runs/phase3/adapters/`, and Whisper small in `data/models/`.
- **A new voice has only the general system.** A personalised one must first be trained on that person's recordings.
- **Privacy:** the engine answers only the page on this computer. A recording is kept in memory while it is read, then
  forgotten. Do not record participants before ethics approval, not even to try the page.
- **Talk uses the personalised system when there is one**, and offers the general system's words when they differ. It does
  not yet check which one is better for each person. M03 was not helped by personalisation, so this must be built.
- **Talk lets a person speak for up to 5 minutes.** Whisper reads at most 30 seconds, so longer speech is cut at the
  quietest moments and the parts are joined. Shorter speech is read exactly as in the study. The study used short
  recordings, so its error rates do not say how accurate long speech is.
- **Reading aloud uses only voices installed on the device.** Other browser voices send the words over the internet.
- **Kept phrases are forgotten** when the page is closed. Saving them needs the consent step, which is not built yet.
- "Personalised" on the Try it screen is system C. It was fixed in advance, not picked because it scored best.
