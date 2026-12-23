# The front-end: speak and compare

The screens are in `web/` (branch `pt11-website`). The speech engine is `pt11/server.py`. Both run on your own computer.

**Terminal 1**, in `research/`:

    .venv/bin/python -m pt11.server --quick    # now: practice mode, a tiny model, NOT real results
    .venv/bin/python -m pt11.server            # later: Whisper small and your finished Phase 3 models

**Terminal 2**, in `web/`:

    npm install && npm run build
    npx next start -p 3217

Then open http://localhost:3217.

| Screen | What it does |
|---|---|
| Try it | Record or open a sound, and see what the general and the personalised system write |
| Recordings | Play a test recording and compare systems A to D |
| Results | Errors for each speaker, with the 95% range, and the effect of more speech |

- **Real results appear by themselves** once `runs/phase3` (and `runs/phase4`) from Kaggle are copied into `research/runs/`.
- **A new voice has only the general system.** A personalised one must first be trained on that person's recordings.
- **Privacy:** the engine answers only the page on this computer. A recording is kept in memory while it is read, then
  forgotten. Do not record participants before ethics approval, not even to try the page.
- "Personalised" on the Try it screen is system C. It was fixed in advance, not picked because it scored best.
