"use client";
import { useEffect, useRef, useState } from "react";
import { EngineNotice, useEngine, Written } from "@/components/engine";
import { Recorder } from "@/components/recorder";
import { ask, EngineError, type Reading, wrongText } from "@/lib/engine";
import { MAX_SECONDS, toWav } from "@/lib/wav";

type Answer = { general: Reading; personalised: Reading | null };

export default function TryIt() {
  const { status } = useEngine();
  const [speaker, setSpeaker] = useState("");
  const [said, setSaid] = useState("");
  const [busy, setBusy] = useState(false);
  const [problem, setProblem] = useState("");
  const [answer, setAnswer] = useState<Answer | null>(null);
  const [heard, setHeard] = useState("");
  const wav = useRef<ArrayBuffer | null>(null);
  const file = useRef<HTMLInputElement>(null);
  useEffect(() => () => URL.revokeObjectURL(heard), [heard]);

  // An answer belongs to one voice, so it must not stay on screen under another.
  function choose(voice: string) {
    setSpeaker(voice);
    setAnswer(null);
    setProblem("");
  }

  async function read(sound: ArrayBuffer) {
    setBusy(true);
    setProblem("");
    setAnswer(null);
    try {
      const q = new URLSearchParams({ speaker, said });
      setAnswer(await ask<Answer>(`/transcribe?${q}`, { method: "POST", body: sound }));
    } catch (e) {
      setProblem(e instanceof EngineError ? e.message : "Something went wrong. Try again.");
    } finally {
      setBusy(false);
    }
  }

  async function open(sound: Blob) {
    setProblem("");
    try {
      wav.current = await toWav(sound);
    } catch (e) {
      setProblem(e instanceof RangeError ? `Use a recording of ${MAX_SECONDS} seconds or less.` : "This recording could not be opened. Try again, or choose a WAV or MP3 file.");
      return;
    }
    setHeard(URL.createObjectURL(new Blob([wav.current], { type: "audio/wav" })));
    await read(wav.current);
  }

  return (
    <div className="tool wrap">
      <h1>Speak, and compare what each system writes</h1>
      <EngineNotice />
      <div className="bench">
        <section className="controls" aria-label="Your recording">
          <fieldset disabled={busy}>
            <legend>Whose voice is it?</legend>
            <label className="choice">
              <input type="radio" name="voice" checked={speaker === ""} onChange={() => choose("")} />
              <span>A new voice</span>
            </label>
            {status?.speakers.map((s) => (
              <label className="choice" key={s}>
                <input type="radio" name="voice" checked={speaker === s} onChange={() => choose(s)} />
                <span>Study speaker {s}</span>
              </label>
            ))}
          </fieldset>
          <Recorder disabled={!status || busy} onSound={open} onProblem={setProblem} />
          <button type="button" className="quiet" disabled={!status || busy} onClick={() => file.current?.click()}>Choose a sound file</button>
          <input ref={file} type="file" accept="audio/*" hidden
                 onChange={(e) => { const f = e.target.files?.[0]; e.target.value = ""; if (f) void open(f); }} />
          <label className="field">
            What was really said? <span>Optional. It lets us mark the wrong words.</span>
            <input type="text" value={said} maxLength={300} autoComplete="off" onChange={(e) => setSaid(e.target.value)} />
          </label>
          {heard && (
            <div className="again">
              <audio controls src={heard} aria-label="Your recording" />
              <button type="button" className="quiet" disabled={busy || !status} onClick={() => wav.current && void read(wav.current)}>Read it again</button>
            </div>
          )}
        </section>

        <section className="answers" aria-label="What each system wrote" aria-live="polite" aria-busy={busy}>
          {problem && <p className="problem" role="alert">{problem}</p>}
          <Panel title="General system" about="Has never heard this person." reading={answer?.general} busy={busy} />
          <Panel title="Personalised system" about="Has learned from this person’s own recordings." personal
                 reading={answer?.personalised ?? undefined} busy={busy && speaker !== ""}
                 empty={speaker ? undefined : "There is no personalised system for a new voice yet. It must first learn from that person’s recordings."} />
          <p className="hint">Your recording is read on this computer, then forgotten. It is not saved or sent anywhere.</p>
        </section>
      </div>
    </div>
  );
}

function Panel({ title, about, reading, busy, personal, empty }: {
  title: string; about: string; reading?: Reading; busy: boolean; personal?: boolean; empty?: string;
}) {
  return (
    <article className={`panel ${personal ? "personal" : ""}`}>
      <h2>{title}</h2>
      <p className="about">{about}</p>
      {busy ? <p className="waiting">Reading the recording. This can take a few minutes on a slow computer.</p>
        : reading ? <><Written reading={reading} />{wrongText(reading) && <p className="count">{wrongText(reading)}</p>}</>
        : <p className="waiting">{empty ?? "The words will appear here."}</p>}
    </article>
  );
}
