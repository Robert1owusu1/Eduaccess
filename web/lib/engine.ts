// The speech engine runs on the same computer as the browser. Nothing is sent over the internet.
export const ENGINE = "http://127.0.0.1:8017";

export type Word = { word: string; right: boolean | null };
export type Reading = { words: Word[]; wrong: number | null; total: number | null };
export type Status = { model: string; practice: boolean; speakers: string[] };
export type SystemName = "A" | "B" | "C" | "D";
export type StudyRecording = { id: string; speaker: string; reference: string; systems: Partial<Record<SystemName, Reading>> };
type Row = Record<string, string>;
export type Results = { practice: boolean; systems: Row[]; differences: Row[]; minutes: Row[] };

export const SYSTEM_LABEL: Record<SystemName, string> = {
  A: "General",
  B: "Shared dysarthric",
  C: "Personalised",
  D: "Shared, then personalised",
};

/** The public website must never contact a visitor's own computer. */
export const onOwnComputer = (host: string) => host === "localhost" || host === "127.0.0.1";

/** An error with a message that can be shown to the user as it is. */
export class EngineError extends Error {}

export async function ask<T>(path: string, init?: RequestInit): Promise<T> {
  if (!onOwnComputer(location.hostname)) throw new EngineError("The speech engine is not available on the public website.");
  let reply: Response;
  try {
    reply = await fetch(ENGINE + path, init);
  } catch {
    throw new EngineError("The speech engine stopped answering. Start it again, then retry.");
  }
  const body = await reply.json();
  if (!reply.ok) throw new EngineError(body.error ?? "The speech engine could not do this.");
  return body as T;
}

export const wrongText = (r: Reading) =>
  r.wrong === null ? null : r.wrong === 0 ? "Every word right" : `${r.wrong} ${r.wrong === 1 ? "error" : "errors"} in ${r.total} ${r.total === 1 ? "word" : "words"}`;
