# PT11 research code

Compares general and personalised speech recognition for adults with dysarthria caused by cerebral palsy, in English.
This folder is separate from the older EduAccess app in the rest of the repository.

| System | Learns from |
|---|---|
| A. General | nothing (`openai/whisper-small` as released) |
| B. Shared dysarthric | the other dysarthric speakers, never the test speaker |
| C. Personalised | the test speaker, starting from A |
| D. Shared, then personalised | the test speaker, starting from that speaker's B |

## Status

| Phase | State |
|---|---|
| 1. Data check and splits | done, see [docs/phase1.md](docs/phase1.md) |
| 2. Baseline | done on 24 December 2026, see [docs/phase2.md](docs/phase2.md) |
| 3. Personalisation | done on 24 December 2026, see [docs/phase3.md](docs/phase3.md) |
| 4. Data amount | done on 25 December 2026, see [docs/phase4.md](docs/phase4.md) |
| 5. Ghana recordings | loader and guide ready; no recordings until ethics approval; see [docs/phase5.md](docs/phase5.md) |
| 6. Demonstration | not started |

**Phases 2, 3 and 4 have real results on TORGO. There are no Ghanaian recordings or results yet.**

## Folders

- `pt11/` code, `configs/` settings, `tests/` tests, `notebooks/` one Kaggle notebook per phase
- `metadata/torgo_speakers.yaml` diagnosis of each speaker, with its source
- `splits/torgo_v1/` the frozen split: which recording is for training, validation or testing
- `data/` and `runs/` are created on your machine and never committed

## Run Phase 1

```bash
cd research
pip install -e ".[dev]"
python -m pt11.phase1 --quick     # small sample, NOT a real result
python -m pt11.phase1             # all of TORGO (downloads 1.6 GB the first time)
python -m pt11.phase2 --quick     # tiny model, 6 clips, NOT a real result
python -m pt11.phase2             # the real baseline (GPU)
python -m pt11.phase3 --quick     # tiny model, slow on a weak CPU, NOT a real result
python -m pt11.phase3             # systems A to D (GPU); run after Phase 2
python -m pt11.phase4             # minutes of speech (GPU); run after Phase 3
python -m pt11.check              # which system each person gets; needs a running pt11.server
python -m pt11.people reset TEST01  # a new PIN for a profile
python -m pt11.server --quick     # speech engine for the screens in web/; see docs/frontend.md
python -m pt11.ghana demo         # Ghana loader, tried with artificial beeps
pytest
```

On Kaggle, use `notebooks/phase1_data_check.ipynb`. Phase 1 needs no GPU.

Never commit audio, trained models, passwords or participant details.
