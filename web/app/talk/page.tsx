"use client";
import { useEffect, useRef, useState } from "react";
import { EngineNotice, useEngine } from "@/components/engine";
import { clock, Recorder } from "@/components/recorder";
import { useSpeak } from "@/components/speak";
import { ask, EngineError, type Reading } from "@/lib/engine";
import { firstSystem, otherWords, READY_PHRASES, replaceWord, sameWords, toWords, withoutLoops } from "@/lib/talk";
import { encodeWav, splitSpeech, toSamples } from "@/lib/wav";

type Answer = { general: Reading; personalised: Reading | null };
type Message = { words: string[]; other: string[]; cut?: boolean }; // other: the second system's words, if different. cut: repeats were removed
type Progress = { part: number; parts: number; words: string };
type Editing = { kind: "word"; at: number } | { kind: "all" } | null;
const MAX_TALK = 300; // seconds; only a safety net for a microphone that was left on
const NOTHING: Message = { words: [], other: [] };
const written = (r: Reading | null) => r?.words.map((w) => w.word) ?? [];

export default function Talk() {
  const { status, local } = useEngine();
  const [voice, setVoice] = useState("");
  const [busy, setBusy] = useState(false);
  const [progress, setProgress] = useState<Progress | null>(null);
  const [listening, setListening] = useState(false);
  const [problem, setProblem] = useState("");
  const [note, setNote] = useState(""); // announced to screen readers
  const [used, setUsed] = useState(0); // counts ready phrases pressed
  const [message, setMessage] = useState<Message>(NOTHING);
  const [before, setBefore] = useState<Message[]>([]); // earlier versions, for Undo
  const [editing, setEditing] = useState<Editing>(null);
  const [draft, setDraft] = useState("");
  const [kept, setKept] = useState<string[]>([]);
  const { ready, speaking, speak, stop } = useSpeak(setProblem);
  const file = useRef<HTMLInputElement>(null);
  const box = useRef<HTMLElement>(null);
  const heading = useRef<HTMLHeadingElement>(null);
  const input = useRef<HTMLTextAreaElement>(null);
  const large = useRef<HTMLDialogElement>(null);
  const actions = useRef<HTMLDivElement>(null);

  const first = firstSystem(voice, status?.choices?.[voice]);
  const text = message.words.join(" ");
  const locked = listening || busy; // the words and the voice cannot change under a recording
  const offered = editing?.kind === "word" ? otherWords(message.words, message.other)[editing.at] : null;

  useEffect(() => {
    if (editing) input.current?.focus();
  }, [editing]);
  // On a phone the words are below the button, so bring them into view.
  useEffect(() => {
    const b = box.current;
    if ((busy || editing) && b && b.getBoundingClientRect().top > innerHeight * 0.5) b.scrollIntoView();
  }, [busy, editing]);
  // A ready phrase needs no checking, so go straight to saying or showing it.
  useEffect(() => {
    if (!used) return;
    box.current?.scrollIntoView({ block: "nearest" });
    actions.current?.querySelector<HTMLButtonElement>("button:enabled")?.focus({ preventScroll: true });
  }, [used]);

  function change(next: Message) {
    stop();
    setProblem("");
    setNote("");
    if (next.words.join(" ") !== text) setBefore((b) => [...b, message]);
    setMessage(next);
    finish();
  }

  /** Closes the editor. The focused control is about to disappear, so focus moves to the heading above it. */
  function finish() {
    if (editing) heading.current?.focus();
    setEditing(null);
  }

  function undo() {
    stop();
    setNote("");
    setMessage(before.at(-1) ?? NOTHING);
    setBefore((b) => b.slice(0, -1));
    finish();
    heading.current?.focus();
  }

  function edit(next: NonNullable<Editing>) {
    stop();
    setDraft(next.kind === "word" ? message.words[next.at]! : text);
    setEditing(next);
  }

  const save = (value: string) =>
    change(editing?.kind === "word" ? { ...message, words: replaceWord(message.words, editing.at, value) } : { words: toWords(value), other: [] });

  function keep() {
    if (kept.includes(text) || READY_PHRASES.includes(text)) return;
    setKept((k) => [text, ...k]);
    setNote("Phrase kept");
  }

  function listen(active: boolean) {
    if (active) stop();
    setListening(active);
  }

  // Words belong to one person, so they must not stay on screen under another voice.
  function choose(next: string) {
    stop();
    setVoice(next);
    setMessage(NOTHING);
    setBefore([]);
    setEditing(null);
    setKept([]);
    setNote("");
    setProblem("");
  }

  async function read(sound: Blob) {
    setProblem("");
    setBusy(true);
    const words: string[] = [], second: string[] = []; // the chosen system's words, and the other one's
    let cut = false;
    const show = () => change({ words, other: sameWords(words, second) ? [] : second, cut });
    try {
      const samples = await toSamples(sound, MAX_TALK).catch((e) => {
        throw new EngineError(e instanceof RangeError ? `Use a recording of ${MAX_TALK / 60} minutes or less.` : "This recording could not be opened. Try again.");
      });
      const parts = splitSpeech(samples);
      for (const [i, part] of parts.entries()) {
        if (parts.length > 1) setProgress({ part: i + 1, parts: parts.length, words: words.join(" ") });
        const a = await ask<Answer>(`/transcribe?${new URLSearchParams({ speaker: voice })}`, { method: "POST", body: encodeWav(part) });
        const general = written(a.general), personalised = written(a.personalised);
        const [chosen, other] = first.personalised ? [personalised, general] : [general, personalised];
        const best = chosen.length ? chosen : other; // one system may hear nothing
        const clean = withoutLoops(best);
        cut ||= clean.join(" ") !== best.join(" ");
        words.push(...clean);
        second.push(...withoutLoops(other.length ? other : best));
      }
      if (!words.length) throw new EngineError("No words were found in that recording. Try again, or type the words.");
      show();
    } catch (e) {
      const why = e instanceof EngineError ? e.message : "Something went wrong. Try again.";
      if (words.length) show(); // keep what was already read
      setProblem(words.length ? `Only the first part was read. ${why}` : why);
    } finally {
      setBusy(false);
      setProgress(null);
    }
  }

  const isKept = kept.includes(text) || READY_PHRASES.includes(text);
  const sayButton = ready !== false && (
    <button type="button" className="button" disabled={!ready} onClick={() => (speaking ? stop() : speak(text))}>
      {speaking ? "Stop the voice" : "Say it aloud"}
    </button>
  );

  return (
    <div className="tool wrap">
      <h1>Talk</h1>
      <p className="intro">Speak, and take the time you need. Check the words, then show them to the other person or have them read aloud.</p>
      <EngineNotice />
      {local && (
        <div className="talk">
          <section className="controls" aria-label="Speak">
            {!!status?.speakers.length && (
              <label className="field">
                Whose voice is it? <span>Changing this clears your words and the phrases you kept.</span>
                <select value={voice} disabled={locked} onChange={(e) => choose(e.target.value)}>
                  <option value="">A new voice</option>
                  {status.speakers.map((s) => <option key={s} value={s}>Study speaker {s}</option>)}
                </select>
              </label>
            )}
            {first.why && <p className="hint">{first.why}</p>}
            <Recorder max={MAX_TALK} disabled={!status || busy} onActive={listen} onSound={read} onProblem={setProblem} />
            <button type="button" className="quiet" disabled={!status || locked} onClick={() => file.current?.click()}>Choose a sound file</button>
            <input ref={file} type="file" accept="audio/*" hidden
                   onChange={(e) => { const f = e.target.files?.[0]; e.target.value = ""; if (f) { stop(); void read(f); } }} />
          </section>

          <section className="message" ref={box} aria-labelledby="your-words" translate="no">
            <h2 id="your-words" ref={heading} tabIndex={-1}>Your words</h2>
            {/* Read out in one piece when the words change. The buttons below would be announced one by one. */}
            <p className="sr" role="status">{listening || problem ? "" : busy ? "Reading your recording." : note || text}</p>
            {problem && <p className="problem" role="alert">{problem}</p>}

            {listening ? <p className="waiting">Listening. Take your time, then press Stop.</p>
              : busy ? <Waiting progress={progress} />
              : editing ? (
                <form className="editor" onSubmit={(e) => { e.preventDefault(); save(draft); }}
                      onKeyDown={(e) => { if (e.key === "Escape") finish(); }}>
                  {editing.kind === "word" && (
                    <p className="spoken">{message.words.map((w, i) => <span key={i}>{i > 0 && " "}{i === editing.at ? <strong>{w}</strong> : w}</span>)}</p>
                  )}
                  {offered && (
                    <button type="button" className="quiet offer" onClick={() => save(offered)}>Change it to “{offered}”</button>
                  )}
                  <label className="field">
                    {editing.kind === "word" ? `Type what “${message.words[editing.at]}” should be` : "Type your words"}
                    <textarea ref={input} value={draft} rows={editing.kind === "word" ? 1 : 3} maxLength={500} autoComplete="off" autoCorrect="off"
                              spellCheck={false} {...{ writingsuggestions: "false" }} // these browser helpers can send words to a company
                              onFocus={(e) => e.target.select()} onChange={(e) => setDraft(e.target.value)}
                              onKeyDown={(e) => {
                                if (e.key !== "Enter" || e.shiftKey || e.nativeEvent.isComposing) return;
                                e.preventDefault();
                                if (!e.repeat && toWords(draft).length) save(draft); // a held key must not save by itself
                              }} />
                  </label>
                  <div className="row">
                    <button type="submit" className="button" disabled={!toWords(draft).length}>Use this</button>
                    {editing.kind === "word" && <button type="button" className="quiet" onClick={() => save("")}>Remove the word</button>}
                    <button type="button" className="quiet" onClick={finish}>Cancel</button>
                  </div>
                </form>
              ) : text ? (
                <>
                  <p className="tap">{message.words.map((w, i) => (
                    <button type="button" key={i} aria-label={`Change ${w}`} onClick={() => edit({ kind: "word", at: i })}>{w}</button>
                  ))}</p>
                  <p className="about">Check the words first, because the system makes mistakes. Press a word to change it.
                    {message.cut && " It got stuck and repeated itself, so the repeats were removed. Some words may be missing."}</p>
                  {!!message.other.length && message.other.length <= 30 && !sameWords(message.words, message.other) && (
                    <button type="button" className="quiet offer" onClick={() => change({ words: message.other, other: message.words })}>
                      Or did you say: “{message.other.join(" ")}”
                    </button>
                  )}
                  <div className="row" ref={actions}>
                    {sayButton}
                    <button type="button" className="button" onClick={() => large.current?.showModal()}>Show it large</button>
                  </div>
                  <div className="row">
                    <button type="button" className="quiet" onClick={() => edit({ kind: "all" })}>Change all the words</button>
                    <button type="button" className="quiet" aria-disabled={isKept} onClick={keep}>{kept.includes(text) ? "Phrase kept" : "Keep this phrase"}</button>
                    {!!before.length && <button type="button" className="quiet" onClick={undo}>Undo</button>}
                  </div>
                  {ready === false && <p className="about">This device has no English voice of its own, so it cannot read aloud. An internet voice would send your words to a company, so we do not use one.</p>}
                </>
              ) : (
                <>
                  <p className="waiting">Your words will appear here in large letters.</p>
                  <div className="row">
                    <button type="button" className="quiet" onClick={() => edit({ kind: "all" })}>Type it instead</button>
                    {!!before.length && <button type="button" className="quiet" onClick={undo}>Undo</button>}
                  </div>
                </>
              )}
          </section>

          <section className="ready" aria-labelledby="ready-phrases">
            <h2 id="ready-phrases">Ready phrases</h2>
            <p className="hint">Press one to put it in “Your words”. Phrases you keep stay here until you change the voice or leave this page.</p>
            <ul className="phrases" translate="no">
              {[...kept, ...READY_PHRASES].map((p) => (
                <li key={p}><button type="button" aria-pressed={p === text} disabled={locked} onClick={() => { change({ words: toWords(p), other: [] }); setUsed((n) => n + 1); }}>{p}</button></li>
              ))}
            </ul>
          </section>
          <p className="hint limits">Do not use this in an emergency or for medical decisions. Your recording and words stay on this computer and are not saved.</p>
        </div>
      )}

      <dialog ref={large} className="large" aria-label="Your words, shown large" translate="no" onClose={stop}>
        <p tabIndex={0} style={{ fontSize: `clamp(2.25rem, ${text.length < 40 ? 11 : text.length < 100 ? 7.5 : 5}vw, 9rem)` }}><span>{text}</span></p>
        {problem && <p className="problem" role="alert">{problem}</p>}
        <div className="row">
          {sayButton}
          <button type="button" className="quiet" onClick={() => large.current?.close()}>Close</button>
        </div>
      </dialog>
    </div>
  );
}

/** Long speech is read in parts, and the words of finished parts are shown at once. */
function Waiting({ progress }: { progress: Progress | null }) {
  const [seconds, setSeconds] = useState(0);
  useEffect(() => {
    const timer = setInterval(() => setSeconds((s) => s + 1), 1000);
    return () => clearInterval(timer);
  }, []);
  return (
    <>
      {progress?.words && <p className="spoken">{progress.words} …</p>}
      <p className="waiting">Reading your recording{progress && `, part ${progress.part} of ${progress.parts}`}. {!progress && seconds >= 15 && "The first one takes longer, because the system is starting."}</p>
      <p className="count" aria-hidden="true">{clock(seconds)}</p>
    </>
  );
}
