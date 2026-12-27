# Product

<!-- impeccable:product-schema 1 -->

## Platform

web

## Users
Primary: adults in Ghana with cerebral palsy whose speech is hard for others to understand, and their families. They want to know what this study is, whether it could help, and what their rights would be.
Secondary: the supervisor and examiners, who need the method and the current state of the work.

## Product Purpose
The front-end of the research system for project PT11, "Personalised Speech Recognition for Improving Communication with Speech-Impaired Users in Ghana" (BTech Computer Technology, 2026/2027). Someone speaks or opens a recording and sees what the general and the personalised systems write, side by side. It also shows the test recordings and the results for each speaker. Supporting pages explain the study.

## Positioning
The study asks whether speech recognition should learn one person's voice, instead of asking that person to speak differently. It reports every speaker, including anyone it does not help.

## Capabilities and Constraints
- No login, no database, no analytics. The earlier teacher dashboard is removed (kept in git history).
- The working screens need the speech engine (`python -m pt11.server` in research/) on the same computer. Recordings never leave it and are not saved. On the public web address only the explanations work.
- A new voice has only the general system until a model has learned that voice.
- PT11 is research. The site is not a service, app or treatment, and must not promise one.
- Ethics approval has not been given. The site must not invite volunteers or collect contact details.
- The site name is temporary (user: "we will find a name later"), so it is set in one place.
- The earlier EduAccess app folders were removed on 24 December 2026; they remain in the git history.

## Evidence on Hand
- The PT11 document: aim, questions, four systems, ethics, limits, published findings with references.
- Our own results: Phases 2 to 4 on the public TORGO recordings, in `research/docs/`. There are no Ghanaian results. No photographs, recordings, testimonials, partners or approvals exist. Never fabricate them.

## Product Principles
1. The system fails to understand; the speaker does not fail to speak.
2. Say what is not known as clearly as what is.
3. Plain words first; the technical detail is there for those who want it.
4. Never speak for people with cerebral palsy or picture them as objects of pity.

## Accessibility & Inclusion
Many readers also have limited movement. WCAG 2.2 AA, large targets, few precise movements, full keyboard use, works at 200% zoom, on small phones and slow connections, reduced motion respected.
