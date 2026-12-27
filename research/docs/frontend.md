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

Then open http://localhost:3217 and choose **Try it** or **Recordings** in the menu.

| Screen | What it does |
|---|---|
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
- "Personalised" on the Try it screen is system C. It was fixed in advance, not picked because it scored best.
