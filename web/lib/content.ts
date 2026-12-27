// The site's facts, all taken from the PT11 document. Change the temporary name here.
export const SITE_NAME = "Know My Voice";
export const PROJECT_TITLE =
  "Personalised Speech Recognition for Improving Communication with Speech-Impaired Users in Ghana";

export type State = "done" | "ready" | "waiting";
export const STATE_LABEL: Record<State, string> = {
  done: "Finished",
  ready: "Prepared, not run yet",
  waiting: "Not started",
};

// Update a state only when the work has really happened. The cloth on the front page is drawn from this list.
export const UPDATED = "December 2026";
export const PARTS: { title: string; text: string; state: State }[] = [
  {
    title: "Check the public recordings",
    text: "We checked an existing collection of English speech and set aside phrases for a fair test.",
    state: "done",
  },
  {
    title: "Test a general system",
    text: "Ordinary speech recognition got 65.1% of words wrong on average, across eight speakers.",
    state: "done",
  },
  {
    title: "Teach it one voice at a time",
    text: "Errors fell to 37.7% on average. It clearly helped seven of the eight speakers, and did not help one.",
    state: "done",
  },
  {
    title: "Find out how much speech is enough",
    text: "Recording can be tiring. About five minutes of speech gave most of the improvement.",
    state: "done",
  },
  {
    title: "Repeat the study in Ghana",
    text: "No one will be recorded until the university gives ethics approval.",
    state: "waiting",
  },
  {
    title: "Ask listeners",
    text: "A small test of whether the written words help strangers understand the speaker.",
    state: "waiting",
  },
];

export const QUESTIONS = [
  "How accurately does a general model recognise English speech affected by cerebral palsy dysarthria?",
  "How much does personalisation improve accuracy for each speaker?",
  "Does starting from a model adapted to other dysarthric speakers give better results than starting from the general model?",
  "How does accuracy change as the amount of speech from one person increases?",
  "Do the improvements hold for speakers in Ghana?",
  "Do unfamiliar listeners understand more when they see text from the personalised model?",
];

export const SYSTEMS = [
  { name: "A. General", learns: "Nothing extra", shows: "The starting point for every comparison" },
  { name: "B. Shared", learns: "Other people with dysarthria, never the person being tested", shows: "Whether learning the condition helps" },
  { name: "C. Personalised", learns: "The person being tested, starting from A", shows: "Whether learning the person helps" },
  { name: "D. Shared, then personalised", learns: "The person being tested, starting from B", shows: "Whether the two benefits add up" },
];

export const STUDIES = [
  {
    study: "Shor and others, 2019",
    who: "17 English speakers with ALS",
    found: "Word errors fell from 33.1% to 10.8% for milder speech, and from 59.7% to 20.9% for severe speech.",
    open: "A different cause of dysarthria",
    href: "https://arxiv.org/abs/1907.13511",
  },
  {
    study: "Raja and others, 2025",
    who: "8 English speakers with cerebral palsy or ALS",
    found: "Average word errors fell from about 71% to 37% with personal adaptation, and to 33% in the best case when a shared model came first.",
    open: "Accent and dialect were not controlled",
    href: "https://arxiv.org/abs/2509.16718",
  },
  {
    study: "Ayoka and others, 2024",
    who: "20 adults in Ghana, 9 with cerebral palsy",
    found: "Word errors with a personalised English app ranged from 9.6% to 83.6%.",
    open: "No comparison with a general model",
    href: "https://doi.org/10.1145/3613904.3641903",
  },
  {
    study: "Salihs and others, 2025",
    who: "57 Akan speakers in Ghana, 53 with cerebral palsy",
    found: "A shared adapted model cut the median word error rate of 84.6% by 21.7% in relative terms.",
    open: "Akan only, and no model adapted to one person",
    href: "https://arxiv.org/abs/2507.02428",
  },
];
