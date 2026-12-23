# EduAccess

**A personalised speech-recognition learning platform for learners with speech and writing difficulties in Ghana.**

A learner hears a question, holds a button and speaks. A speech model
personalised to *their* voice transcribes the answer, the app reads it back,
and the learner confirms before anything is marked. Every confirmed answer
(with guardian consent) helps that learner's model understand them better.

BTech Computer Technology final year project.

## What's in this repository

| Folder | What it is | Stack |
|---|---|---|
| [`supabase/`](supabase) | Database schema, security rules, seed questions, tests | PostgreSQL, Supabase (Auth, Storage, RLS) |
| [`speech-service/`](speech-service) | Transcription API with per-learner adapters | Python, FastAPI, Whisper, PEFT/LoRA |
| [`training/`](training) | Nightly per-learner training with a promotion gate | PyTorch, PEFT, jiwer |
| [`web/`](web) | Public pages for research project PT11 | Next.js 15, TypeScript |
| [`mobile/`](mobile) | Learner app | Flutter (Android first) |
| [`docs/`](docs) | [Architecture](docs/ARCHITECTURE.md) and [privacy and ethics](docs/PRIVACY_AND_ETHICS.md) | |

## Quality at a glance

| Check | Result |
|---|---|
| Database security and behaviour tests | 40 passing |
| Speech service tests (incl. real Whisper + LoRA on a tiny model) | 61 passing, lint clean |
| Training pipeline tests (incl. end-to-end LoRA training) | 19 passing, lint clean |
| Dashboard | type-check, unit tests and production build passing |
| CI | GitHub Actions runs all of the above on every push |

## Getting started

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

### 3. Teacher dashboard
```bash
cd web
cp .env.example .env.local      # fill in
npm install && npm run dev      # http://localhost:3000
```
Sign up as a teacher, create a class, assign the *Input and Output Devices*
topic, and add a learner. Write down the code and PIN shown.

### 4. Learner app
See [`mobile/README.md`](mobile/README.md). Sign in with the learner's code and PIN.

### 5. Training (when consented recordings exist)
See [`training/README.md`](training/README.md). Runs on a free Colab or Kaggle GPU.

## Running all tests
```bash
scripts/test_db.sh                                    # needs PostgreSQL 15+ binaries
(cd speech-service && pytest -q)
(cd training && pytest -q)
(cd web && npm run typecheck && npm test && npm run build)
(cd mobile && flutter test)
```
