// Profiles and consent. The rules are enforced by the engine (pt11/people.py); this is what the page knows about them.
import { ask } from "./engine.ts";

export type Question = { id: string; needed: boolean; title: string; text: string };
export type Consent = {
  version: string; practice: boolean; approved: boolean;
  about: { title: string; text: string }[]; adult: string; questions: Question[];
};
export type Answers = Record<string, boolean | undefined>; // undefined: not answered yet
export type Profile = { code: string; practice: boolean; answers: Record<string, boolean>; when: string; outdated: boolean; why_not_record: string };

export const getConsent = () => ask<Consent>("/consent");
/** The session goes in the body, never in the address, so it cannot end up in the browser's history. */
export const people = <T>(action: string, data: object) => ask<T>(`/people/${action}`, { method: "POST", body: JSON.stringify(data) });

/** The questions that were answered with no, although a profile needs a yes. */
export const refused = (questions: Question[], answers: Answers) => questions.filter((q) => q.needed && answers[q.id] === false);
export const complete = (questions: Question[], answers: Answers) => questions.every((q) => answers[q.id] !== undefined);
export const allNo = (questions: Question[]) => Object.fromEntries(questions.map((q) => [q.id, false]));

/** The same rules as in the engine, so that a problem is shown while the person is still on that screen. */
export function pinProblem(pin: string): string {
  if (!/^[0-9]{6,12}$/.test(pin)) return "Use 6 to 12 numbers.";
  const steps = new Set([...pin].slice(1).map((n, i) => Number(n) - Number(pin[i])));
  return steps.size === 1 && [0, 1, -1].includes([...steps][0]!) ? "That PIN is too easy to guess. Use another one." : "";
}
