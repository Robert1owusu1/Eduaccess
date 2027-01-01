// The words on the Talk screen: splitting, comparing and correcting them.

import type { Choice } from "./engine.ts";

export const READY_PHRASES = [
  "Hello. I have a speech difficulty. Please give me a little time.",
  "I am using this screen to help you understand me.",
  "Yes.",
  "No.",
  "Please say that again.",
  "That is not what I meant. Let me try again.",
  "Thank you.",
];

export const toWords = (text: string): string[] => text.trim().split(/\s+/).filter(Boolean);
const plain = (word: string) => word.toLowerCase().replace(/[^\p{L}\p{N}']/gu, "");
export const sameWords = (a: string[], b: string[]) =>
  a.map(plain).filter(Boolean).join(" ") === b.map(plain).filter(Boolean).join(" ");

/** Whisper can get stuck and write the same thing many times. Runs of five or more become one. */
export function withoutLoops(words: string[]): string[] {
  const out: string[] = [];
  for (let i = 0; i < words.length; ) {
    let skip = 1;
    for (let size = 1; size <= 4 && skip === 1; size++) {
      const at = (n: number) => words.slice(i + n * size, i + (n + 1) * size).map(plain).join(" ");
      let times = 1;
      while (i + (times + 1) * size <= words.length && at(times) === at(0)) times++;
      if (times >= 5) {
        out.push(...words.slice(i, i + size));
        skip = times * size;
      }
    }
    if (skip === 1) out.push(words[i]!);
    i += skip;
  }
  return out.map((w) => w.replace(/(\p{L}{1,6}?)\1{5,}/gu, "$1")); // the same inside one word: "usususususus"
}

/** For each word, the different word the other system wrote in the same place, if there is one. */
export function otherWords(words: string[], other: string[]): (string | null)[] {
  const a = words.map(plain), b = other.map(plain);
  const cost = a.concat("").map((_, i) => b.concat("").map((_, j) => (i === 0 ? j : j === 0 ? i : 0)));
  const swap = (i: number, j: number) => cost[i - 1]![j - 1]! + (a[i - 1] === b[j - 1] ? 0 : 1);
  for (let i = 1; i <= a.length; i++)
    for (let j = 1; j <= b.length; j++) cost[i]![j] = Math.min(swap(i, j), cost[i - 1]![j]! + 1, cost[i]![j - 1]! + 1);
  const found: (string | null)[] = words.map(() => null);
  let i = a.length, j = b.length;
  while (i && j) {
    if (a[i - 1] === b[j - 1]) i--, j--;
    else if (cost[i]![j] === cost[i]![j - 1]! + 1) j--; // an extra word on the other side has no partner here
    else if (cost[i]![j] === swap(i, j)) found[--i] = other[--j]!;
    else i--;
  }
  return found;
}

/** Puts new text in place of one word. Empty text removes it; several words are allowed. */
export const replaceWord = (words: string[], at: number, text: string) => [...words.slice(0, at), ...toWords(text), ...words.slice(at + 1)];

/** Which system's words are shown first for this voice, and why. An unchecked voice gets the general system. */
export function firstSystem(voice: string, choice?: Choice): { personalised: boolean; why: string } {
  if (!voice) return { personalised: false, why: "" };
  if (!choice) return { personalised: false, why: "We use the general system, because the personalised one has not been checked for this voice yet." };
  const personalised = choice.system === "C";
  const errors = `the personalised system made ${choice.personalised_errors} errors and the general one ${choice.general_errors}`;
  return {
    personalised,
    why: personalised
      ? `We use the personalised system. On ${choice.clips} of this person’s recordings, ${errors}.`
      : `We use the general system. On ${choice.clips} of this person’s recordings, ${errors}, so the personalised one was not clearly better.`,
  };
}

type Voice = Pick<SpeechSynthesisVoice, "lang" | "localService">;

/** An English voice installed on this device. Other voices send the words over the internet, so they are never used. */
export function pickVoice<V extends Voice>(voices: readonly V[]): V | null {
  const own = voices.filter((v) => v.localService && /^en\b/i.test(v.lang.replace("_", "-")));
  const speaks = (lang: string) => own.find((v) => v.lang.replace("_", "-").toLowerCase() === lang);
  return speaks("en-gh") ?? speaks("en-gb") ?? own[0] ?? null;
}
