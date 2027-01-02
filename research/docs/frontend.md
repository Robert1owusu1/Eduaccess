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

Then open http://localhost:3217 and choose **Talk**, **Profile**, **Try it** or **Recordings** in the menu.

| Screen | What it does |
|---|---|
| Talk | Speak, correct the words, then show them large or have them read aloud. For using the system, not for studying it |
| Profile | Read or hear the explanation, agree or refuse, sign in, change an answer, stop taking part |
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
- **Talk uses the system that was chosen for each person**, and offers the other system's words when they differ. To make
  the choices, run `python -m pt11.check` while the engine is running, then start the engine again. It took about an hour and a half on
  the project laptop, and it can be stopped and continued.
- **The rule:** a person gets the personalised system only if it is clearly better on their own validation recordings
  (the whole 95% range shows fewer errors). In every other case, also when nothing was checked, they get the general
  system. The test recordings have no part in the choice. The validation recordings also helped to set the number of
  training rounds, so they can flatter the personalised system a little.
- **Profiles are practice only** until the university approves the study. They are called `TEST01`, `TEST02` and so on, and
  can never be used for recording, not even after the approval. Do not make one for a real person.
- **A profile holds** a code, a scrambled PIN and every answer with its date. It has no name, age or diagnosis. Each
  person has a folder in `pt11_people` in your home folder, which only your own user account can open. It is not
  encrypted yet, so turn on disk encryption before real use. For a forgotten PIN: `python -m pt11.people reset TEST01`.
- **Before real people can join**, both must be true. The supervisor and the ethics committee have approved the words in
  `pt11/assets/consent.json`, every `[TO FILL IN]` is filled in, and `approved` is `true`. And `pt11_people/ethics.yaml`
  shows the approval (copy it from `templates/ghana/`). Start the engine again afterwards.
- **If the words change, everyone is asked again**, because a person agreed only to the words they saw. Saying no always works.
- **For the next steps:** every part that records, keeps or uses a voice must first ask `People.why_not_record`. Deleting
  a profile is not built yet. Until then, delete that person's folder by hand.
- **Talk lets a person speak for up to 5 minutes.** Whisper reads at most 30 seconds, so longer speech is cut at the
  quietest moments and the parts are joined. Shorter speech is read exactly as in the study. The study used short
  recordings, so its error rates do not say how accurate long speech is.
- **Reading aloud uses only voices installed on the device.** Other browser voices send the words over the internet.
- **Kept phrases are forgotten** when the page is closed. Saving them needs the consent step, which is not built yet.
- "Personalised" on the Try it screen is system C. It was fixed in advance, not picked because it scored best.
