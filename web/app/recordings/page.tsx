"use client";
import { useEffect, useState } from "react";
import { EngineNotice, useEngine, Written } from "@/components/engine";
import { ask, ENGINE, type StudyRecording, SYSTEM_LABEL, type SystemName, wrongText } from "@/lib/engine";

export default function Recordings() {
  const { status } = useEngine();
  const [picked, setPicked] = useState("");
  const [list, setList] = useState<StudyRecording[]>([]);
  const [id, setId] = useState("");
  const [problem, setProblem] = useState("");
  const speaker = picked || status?.speakers[0] || "";

  useEffect(() => {
    if (!speaker) return;
    let current = true;
    ask<StudyRecording[]>(`/recordings?speaker=${speaker}`).then(
      (l) => { if (current) { setList(l); setId(l[0]?.id ?? ""); setProblem(""); } },
      (e: Error) => current && setProblem(e.message),
    );
    return () => { current = false; };
  }, [speaker]);
  const at = list.findIndex((r) => r.id === id);
  const open = list[at];

  return (
    <div className="tool wrap">
      <h1>Test recordings from the study</h1>
      <EngineNotice />
      {problem && <p className="problem" role="alert">{problem}</p>}
      {status && !status.speakers.length && (
        <p className="empty">There are no test recordings to show yet. They appear here after the personalisation experiment (Phase 3) has run.</p>
      )}
      {!!status?.speakers.length && (
        <div className="bench">
          <section className="controls" aria-label="Choose a recording">
            <label className="field">Speaker
              <select value={speaker} onChange={(e) => setPicked(e.target.value)}>
                {status.speakers.map((s) => <option key={s}>{s}</option>)}
              </select>
            </label>
            <h2 className="small">Phrases ({list.length})</h2>
            <ul className="phrases">
              {list.map((r) => (
                <li key={r.id}><button type="button" aria-pressed={r.id === id} onClick={() => setId(r.id)}>{r.reference}</button></li>
              ))}
            </ul>
          </section>
          {open && (
            <section className="answers" aria-label="Comparison">
              <div className="turn">
                <button type="button" className="quiet" disabled={at === 0} onClick={() => setId(list[at - 1]!.id)}>Previous</button>
                <p className="hint" role="status">Phrase {at + 1} of {list.length}</p>
                <button type="button" className="quiet" disabled={at === list.length - 1} onClick={() => setId(list[at + 1]!.id)}>Next</button>
              </div>
              <p className="hint">The speaker was asked to say</p>
              <p className="reference">{open.reference}</p>
              <audio key={open.id} controls preload="none" src={`${ENGINE}/audio?id=${encodeURIComponent(open.id)}`} aria-label={`Recording of: ${open.reference}`} />
              <div className="four">{(Object.keys(SYSTEM_LABEL) as SystemName[]).map((s) => {
                const r = open.systems[s];
                return r && (
                  <article key={s} className={`panel ${s === "C" || s === "D" ? "personal" : ""}`}>
                    <h2>{s}. {SYSTEM_LABEL[s]}</h2>
                    <Written reading={r} />
                    <p className="count">{wrongText(r)}</p>
                  </article>
                );
              })}</div>
            </section>
          )}
        </div>
      )}
    </div>
  );
}
