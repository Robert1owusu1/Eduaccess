# Design

**World:** strip-woven smock cloth (fugu/batakari) from northern Ghana. Narrow strips, each different, sewn into one garment: every speaker is studied separately.

- **The cloth is data.** Six strips = six parts of the study in `web/lib/content.ts`. Fully woven = finished, partly woven = prepared but not run, bare threads = not started. Never draw it as decoration that says something untrue. The same facts are always written as text.
- **Pages:** the front page explains the study and leads to Results. Results works for everyone, from `web/lib/results.json`. Try it and Recordings need the speech engine, so the public site explains that and shows no dead controls.
- **Results:** the finding is the page title. General is sky, personalised is indigo, always with the number beside the bar. In the minutes table, shaded and bold means clearly better.
- **Working screens** (Try it, Recordings): white ground, one large round-cornered gold Record button, controls on the left and answers on the right. The personalised answer sits on indigo, the general one on mist. The voice is drawn as threads while recording.
- **Colour:** indigo `#1f2f8a` (masthead, hero, page titles, footer), night `#0d1440` (text), cotton `#ffffff`, mist `#e6ebff`, gold `#ffc540` (main action, current page, focus), wrong-word red `#a11d3f` (always with a wavy underline). Leaf `#3fae7c` appears only in the cloth; sky `#8fa6f2` also marks the general system in Results.
- **Type:** Atkinson Hyperlegible Next only, self-hosted. Drawn so letters are easy to tell apart. Body 19px.
- **Layout:** left-aligned; heading in a 20rem column, reading text beside it at up to 38rem; one column below 60rem. Tables become labelled lists on phones.
- **Motion:** the cloth on the front page weaves once on load. Off when reduced motion is requested.
- **Words:** plain, sentence case, "would" for anything that depends on ethics approval. The system makes mistakes, not the speaker.
