# Personalised speech recognition for speech-impaired users in Ghana (PT11)

BTech Computer Technology final year project. It compares general and personalised speech recognition for adults with
dysarthria caused by cerebral palsy, in English.

- **Research code and results:** [`research/`](research/README.md)
- **Website and screens:** [`web/`](web). To run them with the speech engine, see [`research/docs/frontend.md`](research/docs/frontend.md)

**The project changed direction.** It began as EduAccess, a learning app for schools. That code (`mobile/`, `supabase/`,
`speech-service/` and `training/`) was removed and can still be found in the git history at commit `274d173`. The
documents in `docs/` also describe that earlier plan.

## What's in this repository

| Folder | What it is | Stack |
|---|---|---|
| [`research/`](research) | **PT11 study**: data check, four systems, evaluation, local speech engine | Python, Whisper, PEFT/LoRA |
| [`web/`](web) | Public pages for research project PT11 | Next.js 15, TypeScript |
| [`docs/`](docs) | Earlier EduAccess plan: [architecture](docs/ARCHITECTURE.md) and [privacy and ethics](docs/PRIVACY_AND_ETHICS.md) | |

## Running all tests
```bash
(cd research && pytest -q)
(cd web && npm run typecheck && npm test && npm run build)
```
GitHub Actions runs the website checks on every push. The research tests also run at the start of each Kaggle notebook.
