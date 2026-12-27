// Real scores on the public TORGO recordings, copied by scripts/publish_results.py. Do not edit results.json by hand.
import data from "./results.json" with { type: "json" };

export type System = "A" | "B" | "C" | "D";
const AVERAGE = "average of speakers";
const verdicts = new Map(data.changes.map((c) => [c.speaker, c.verdict]));

export const score = (system: System, speaker: string) => data.systems.find((r) => r.system === system && r.speaker === speaker)!;
export const average = (system: System) => score(system, AVERAGE).wer;
export const verdict = (speaker: string) => verdicts.get(speaker)!;

/** Most difficult for the general system first. */
export const speakers = data.changes.map((c) => c.speaker).filter((s) => s !== AVERAGE)
  .sort((a, b) => score("A", b).wer - score("A", a).wer);
export const helped = ["no", "one", "two", "three", "four", "five", "six", "seven", "eight"][speakers.filter((s) => verdict(s) === "fewer errors").length]!;

export const AMOUNTS = ["0", "1", "2", "5", "10", "all"] as const;
export const AVERAGE_OF_7 = "average of 7";
export const amount = (speaker: string, a: string) => data.minutes.find((r) => r.speaker === speaker && r.amount === a);

export const pct = (x: number) => `${Math.round(x * 100)}%`;
export const one = (x: number) => `${(x * 100).toFixed(1)}%`;
