# Training pipeline

Trains a personal LoRA adapter per learner and promotes it only if it beats
the current one on held-out clips. See `docs/ARCHITECTURE.md` §3.

## Run on Google Colab or Kaggle (free GPU)

```bash
!git clone <your repo> && cd eduaccess/training && pip install -e .
import os
os.environ["SUPABASE_URL"] = "https://YOUR-PROJECT.supabase.co"
os.environ["SUPABASE_SERVICE_KEY"] = "..."      # use Colab secrets, never paste into a shared notebook
os.environ["SPEECH_URL"] = "https://your-speech-service"
os.environ["SPEECH_ADMIN_TOKEN"] = "..."
!eduaccess-train --dry-run              # see what would happen
!eduaccess-train --min-new-clips 20     # train, gate, publish
```

Each run writes `reports/run-<timestamp>.json` with, for every learner: train
and held-out clip counts, loss per epoch, word error rate for the base model,
the previous adapter and the candidate, and the gate's decision. These files
feed your evaluation chapter directly.

## Defaults

| Setting | Value | Why |
|---|---|---|
| Base model | `openai/whisper-small` | Good English accuracy, fits a free GPU |
| LoRA rank / alpha | 8 / 16 on `q_proj`, `v_proj` | About 1% of parameters trained; works with little data |
| Held-out share | 20%, hash-based | Stable across versions |
| Gate | ≥ 8 held-out clips, ≥ 5% relative WER improvement, never worse than base | A learner never gets a worse model |

## Test

```bash
pip install -e ".[dev]" && pytest
```

The tests train on a tiny randomly initialised Whisper, so they run offline in about 30 seconds.
