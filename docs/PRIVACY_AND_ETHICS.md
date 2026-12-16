# Privacy, consent and ethics

EduAccess records the voices of children, some of whom have disabilities.
Protection comes before data collection. This document records what the system
does and what the project team must do outside the software.

## Consent levels

| Level | What the app does |
|---|---|
| `app_only` (default) | Learner uses the app. Audio is sent to the speech service to transcribe, then discarded. Nothing is stored. |
| `app_and_training` | As above, and confirmed answers' audio is kept to improve **this learner's own** model. |
| `withdrawn` | Learner keeps using the app as `app_only`. All existing audio is detached from training at once. |

The teacher must confirm a signed guardian form is on file before adding a
learner. Consent changes record who made them and when.

## Data protection (Ghana Data Protection Act, 2012, Act 843)

- **Minimisation:** learner codes, never names; no diagnoses stored (the
  support notes field is free text limited to 500 characters and teachers are told
  not to enter medical details).
- **Purpose limitation:** recordings are used only to train the same learner's
  adapter. They are never published, shared or pooled into a general model
  without a new, explicit consent.
- **Security:** private storage buckets, row-level security, short-lived signed
  URLs (10 minutes) for teachers, audio deleted from the phone after upload.
- **Erasure:** withdrawing consent detaches audio immediately. To delete
  completely, remove the learner's `recordings/<learner_id>/` folder and
  adapter rows. A one-click erasure tool is on the roadmap.

## Before any pilot (outside the software)

- [ ] University ethics committee approval
- [ ] Head teacher and district education office approval
- [ ] Two-level guardian consent form, plus a child-friendly agreement script
- [ ] A named person responsible for data, and a breach procedure
- [ ] Agreement in writing for any third-party dataset (for example, UG HCI Lab data)
