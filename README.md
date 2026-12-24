# Personalised speech recognition for speech-impaired users in Ghana (PT11)

BTech Computer Technology final year project. It compares general and personalised speech recognition for adults with
dysarthria caused by cerebral palsy, in English.

- **Research code and results:** [`research/`](research/README.md)
- **Website and screens:** [`web/`](web). To run them with the speech engine, see [`research/docs/frontend.md`](research/docs/frontend.md)

**The project changed direction.** `mobile/`, `supabase/`, `speech-service/`, `training/` and the documents in `docs/`
belong to the earlier EduAccess plan, a learning app for schools. They are kept for the record and are not part of PT11.

## What's in this repository

| Folder | What it is | Stack |
|---|---|---|
| [`research/`](research) | **PT11 study**: data check, four systems, evaluation, local speech engine | Python, Whisper, PEFT/LoRA |
| [`supabase/`](supabase) | Database schema, security rules, seed questions, tests | PostgreSQL, Supabase (Auth, Storage, RLS) |
| [`speech-service/`](speech-service) | Transcription API with per-learner adapters | Python, FastAPI, Whisper, PEFT/LoRA |
| [`training/`](training) | Nightly per-learner training with a promotion gate | PyTorch, PEFT, jiwer |
| [`web/`](web) | Public pages for research project PT11 | Next.js 15, TypeScript |
| [`mobile/`](mobile) | Learner app | Flutter (Android first) |
| [`docs/`](docs) | [Architecture](docs/ARCHITECTURE.md) and [privacy and ethics](docs/PRIVACY_AND_ETHICS.md) | |

## Quality at a glance

| Check | Result |
|---|---|
| Database security and behaviour tests | 48 passing |
| Speech service tests (incl. real Whisper + LoRA on a tiny model) | 71 passing, lint clean |
| Training pipeline tests (incl. end-to-end LoRA training) | 19 passing, lint clean |
| Website | type-check, unit tests and production build passing |
| CI | GitHub Actions runs the checks above on every push |

## Running the earlier EduAccess parts

### 1. Supabase
1. Create a project at supabase.com. In *Authentication → Providers → Email*,
   keep email sign-up on for teachers.
2. Apply the schema and seed questions:
   ```bash
   supabase link --project-ref YOUR-REF
   supabase db push                                    # runs supabase/migrations
   psql "$SUPABASE_DB_URL" -f supabase/seed.sql        # 30 Basic 5 computing questions
   ```

### 2. Speech service
```bash
cd speech-service
cp .env.example .env            # fill in Supabase URL and keys
pip install torch --index-url https://download.pytorch.org/whl/cpu
pip install -e ".[ml,dev]"
uvicorn --factory app.main:create_app --reload    # API docs at http://localhost:8000/docs
```
Use `EDUACCESS_TRANSCRIBER=fake` to try the whole stack without downloading Whisper.

### 3. Learner app
See [`mobile/README.md`](mobile/README.md). Sign in with the learner's code and PIN.

### 4. Training (when consented recordings exist)
See [`training/README.md`](training/README.md). Runs on a free Colab or Kaggle GPU.

## Running all tests
```bash
scripts/test_db.sh                                    # needs PostgreSQL 15+ binaries
(cd speech-service && pytest -q)
(cd training && pytest -q)
(cd research && pytest -q)
(cd web && npm run typecheck && npm test && npm run build)
(cd mobile && flutter test)
```
