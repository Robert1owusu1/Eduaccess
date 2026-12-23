# EduAccess — Architecture

EduAccess lets learners with speech and writing difficulties answer school
questions by voice. A speech model personalised to each learner transcribes
the answer, the app reads it back, and the learner confirms before anything is
marked.

## 1. System overview

```mermaid
flowchart LR
  subgraph Phone["Learner app (Flutter)"]
    UI[Practice flow<br/>state machine]
    Q[(Offline queue)]
  end
  subgraph Cloud
    SS[Speech service<br/>FastAPI + Whisper + LoRA]
    subgraph SB[Supabase]
      DB[(Postgres + RLS)]
      ST[(Storage:<br/>recordings, adapters)]
      AU[Auth]
    end
    TP[Training pipeline<br/>nightly job, GPU]
  end
  WEB[Teacher dashboard<br/>Next.js]

  UI -- "WAV + question id<br/>(learner JWT)" --> SS
  SS -- "reads question<br/>with learner JWT" --> DB
  SS -- "downloads active adapter" --> ST
  UI -- "submit_attempt RPC<br/>(graded server-side)" --> DB
  UI -- "consented audio" --> ST
  UI <--> Q
  WEB -- "teacher JWT (RLS)" --> DB
  WEB -- "signed URLs" --> ST
  TP -- "training_clips view" --> DB
  TP -- "new adapter version" --> ST
  TP -- "promote_adapter RPC" --> DB
  TP -- "refresh cache" --> SS
```

| Component | Tech | Responsibility |
|---|---|---|
| Learner app | Flutter | Ask, record, read back, confirm, give feedback; offline queue |
| Speech service | Python, FastAPI, Hugging Face Transformers, PEFT | Transcribe with the learner's personal adapter; match MCQ options; confidence |
| Database | Supabase Postgres | Single source of truth; all access rules enforced here (RLS) |
| Storage | Supabase Storage | Private `recordings` and `adapters` buckets |
| Training pipeline | PyTorch, PEFT | Train per-learner LoRA adapters; promote only if better |
| Teacher dashboard | Next.js, Tailwind | Classes, learner codes and PINs, consent, progress, review and correction |

## 2. The answer flow

```mermaid
sequenceDiagram
  participant L as Learner
  participant A as App
  participant S as Speech service
  participant D as Database
  A->>L: reads question aloud
  L->>A: holds button, speaks
  A->>S: POST /v1/transcriptions (WAV, question_id)
  S->>D: GET question (as the learner, RLS)
  S->>S: Whisper + learner's adapter, option matching
  S-->>A: transcript, readback, confidence, adapter
  A->>L: "Did you say: B. Keyboard?"
  alt Yes
    A->>D: submit_attempt(confirmed text, option, ...)
    D-->>A: is_correct, correct answer, explanation, upload_audio?
    A->>D: upload WAV (only if guardian consented to training)
  else Say it again (counts as a recognition miss, not a wrong answer)
    A->>L: listen again (tap-to-choose after 2 misses)
  end
```

## 3. How each learner's model improves

1. Every **confirmed** voice answer from a learner whose guardian consented to
   training becomes a labelled clip. If a teacher corrects the transcript on
   the dashboard, the correction becomes the label. For multiple choice the
   label is what the learner *said* ("option B"), not the option it stood for
   ("Keyboard"). If the wording is unclear, the clip is left out until a
   teacher corrects it.
2. Clips are split **deterministically** by hashing the attempt id: about 20%
   are held out forever, so every version is scored on audio it never saw.
3. Each night, learners with enough new clips get a fresh LoRA adapter trained
   on Whisper-small (about 1% of the model's parameters).
4. The **promotion gate** compares the candidate against the current adapter
   *and* the base model on the same held-out clips. It promotes only if word
   error rate drops by at least 5% relative, with at least 8 held-out clips.
   Rejected versions are kept in the audit trail.
5. Promotion is one atomic database call. The speech service is told to
   refresh, and the learner's next answer uses the new version.

## 4. Security and privacy model

All rules live in the database, so no client can bypass them.

| Rule | Where it is enforced |
|---|---|
| Teachers see only their own classes, learners, attempts and recordings | RLS policies + `app.teaches_learner()` |
| Learners see only questions from topics assigned to their class | RLS `questions_read` + `app.learner_can_see_topic()` |
| Learners never see answer keys before answering | Answers in separate `question_answers` table; learners have no read policy |
| Grades can't be forged | Attempts inserted only via `submit_attempt()`, which grades server-side; learners have no INSERT privilege |
| Teachers can't change grades | Column-level `UPDATE` grants: only review columns |
| Audio kept only with guardian consent | Storage insert policy checks `consent_level`; `submit_attempt` tells the app whether to upload |
| Withdrawing consent removes audio from training immediately | Trigger detaches `audio_path`; `training_clips` view filters by consent |
| No names stored for learners | Learner codes only; synthetic `.invalid` emails |
| Only the pipeline can promote models | `promote_adapter()` executable by `service_role` only |
| Self sign-up can never create an admin | Role read from `app_metadata`, which only the server can set |
| Users can't change their own role | Column-level `UPDATE` grant on `profiles`: display name only |
| Replays can't reveal other answers | `submit_attempt()` rejects an attempt id reused for another question or learner |
| The speech service can't over-read | Questions are fetched with the *learner's* token; the service key is used only for adapters |
| Logs contain no personal data | API logs record method, path, status and latency only |

These rules are covered by 48 automated database tests
(`supabase/tests/local/10_rls_test.sql`).

## 5. Fairness rules for speech recognition

- **Recognition never decides correctness.** The database grades the text the
  learner confirmed.
- **Biasing never favours the right answer.** For multiple choice, all options
  are given to Whisper equally. For free answers, the topic's whole vocabulary
  (including wrong answers) is used, never the answer alone.
- **A recognition miss is never a wrong answer.** "Say it again" and failed
  transcriptions don't create attempts.
- **No learner is stuck.** Tap-to-choose appears after two misses, when the
  microphone is off, or when offline. Skip is always possible.
- **Results are reported per learner.** The dashboard shows each learner's word
  error rate, first-try rate and tap-fallback rate, never only class averages.

## 6. Key design decisions

| # | Decision | Why | Alternatives considered |
|---|---|---|---|
| 1 | Fine-tune Whisper-small with per-learner LoRA adapters | Strong English base; adapters are a few MB, train in minutes and need little data | Training from scratch (needs far more data); one shared fine-tune (can't adapt to individual voices) |
| 2 | Swap adapters on the server, not on the phone | Improvements reach learners immediately; low-end phones don't run the model | On-device model (planned as future work via whisper.cpp) |
| 3 | Put all access rules in Postgres RLS | One place to audit; every client is equally constrained | Checks in each API (easy to miss one) |
| 4 | Grade in a database function | Answers never reach the device; can't be forged | Grading in the app |
| 5 | Deterministic hash-based held-out split | Comparisons between versions stay fair as data grows | Random split per run (leaks training clips into evaluation) |
| 6 | Supabase instead of a custom backend | Auth, database, storage and RLS in one service | Custom Go/Node API (more to build, deploy and secure) |
| 7 | Practice flow as a plain Dart state machine | Unit-testable without a device | Logic inside widgets |
| 8 | Learners sign in with code + PIN | Children don't need email; no names stored | Email accounts; device-only profiles |

## 7. Testing

| Layer | Tests | How to run |
|---|---|---|
| Database security and behaviour | 48 checks | `scripts/test_db.sh` |
| Speech service | 71 tests (audio, matching, auth, API, real Whisper + PEFT on a tiny model) | `cd speech-service && pytest` |
| Training pipeline | 19 tests (split, WER, gate, LoRA training, end-to-end pipeline) | `cd training && pytest` |
| Dashboard | Type-check, production build, unit tests | `cd web && npm run typecheck && npm test && npm run build` |
| Learner app | Practice flow, offline queue and models | `cd mobile && flutter test` |

## 8. Future work

- Run the personal model on the phone (merged adapter, quantised, whisper.cpp) for offline use.
- Ghanaian languages, starting with Akan, in partnership with the University of Ghana HCI Lab.
- Exam mode with the original audio kept as the official record.
- A wearable communication aid built on the same model.
