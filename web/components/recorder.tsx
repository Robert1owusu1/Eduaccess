"use client";
import { useEffect, useRef, useState } from "react";
import { MAX_SECONDS } from "@/lib/wav";

const THREADS = 96;
const BOUNCE = 500; // a second press this soon (ms) is a shaky hand, not a decision

type Props = { disabled: boolean; max?: number; onActive?: (active: boolean) => void; onSound: (sound: Blob) => void; onProblem: (message: string) => void };

export const clock = (seconds: number) => `${Math.floor(seconds / 60)}:${String(Math.floor(seconds % 60)).padStart(2, "0")}`;

/** One large button: press to start, press again to stop. The voice is drawn as threads while recording. */
export function Recorder({ disabled, max = MAX_SECONDS, onActive, onSound, onProblem }: Props) {
  const [recording, setRecording] = useState(false);
  const [seconds, setSeconds] = useState(0);
  const [full, setFull] = useState(false);
  const [levels, setLevels] = useState<number[]>([]);
  const stop = useRef<(() => void) | null>(null);
  const gone = useRef(false);
  const active = useRef(false); // from the press on Start, so a double press cannot open the microphone twice
  const changed = useRef(-Infinity);
  useEffect(() => {
    gone.current = false;
    return () => {
      gone.current = true;
      stop.current?.();
    };
  }, []);

  function setActive(now: boolean) {
    active.current = now;
    changed.current = performance.now();
    onActive?.(now);
  }

  function press() {
    if (performance.now() - changed.current < BOUNCE) return;
    if (recording) stop.current?.();
    else if (!disabled && !active.current) void start();
  }

  async function start() {
    setActive(true);
    onProblem("");
    let stream: MediaStream;
    try {
      stream = await navigator.mediaDevices.getUserMedia({ audio: true });
    } catch {
      setActive(false);
      onProblem("The microphone is not available. Allow it in the browser, or choose a sound file instead.");
      return;
    }
    if (gone.current) return stream.getTracks().forEach((t) => t.stop());
    const context = new AudioContext();
    const meter = context.createAnalyser();
    meter.fftSize = 2048;
    context.createMediaStreamSource(stream).connect(meter);
    const wave = new Float32Array(meter.fftSize);
    const media = new MediaRecorder(stream);
    const parts: Blob[] = [];
    const end = () => { if (media.state === "recording") media.stop(); };
    const began = performance.now();
    const timer = setInterval(() => {
      meter.getFloatTimeDomainData(wave);
      const loud = Math.sqrt(wave.reduce((s, x) => s + x * x, 0) / wave.length);
      setLevels((l) => [...l, Math.min(1, loud * 6)].slice(-THREADS));
      const s = (performance.now() - began) / 1000;
      setSeconds(s);
      if (s >= max - 0.2) {
        setFull(true);
        end();
      }
    }, 100);
    media.ondataavailable = (e) => parts.push(e.data);
    media.onstop = () => {
      clearInterval(timer);
      stream.getTracks().forEach((t) => t.stop());
      void context.close();
      stop.current = null;
      if (gone.current) return;
      setRecording(false);
      setActive(false);
      onSound(new Blob(parts, { type: media.mimeType }));
    };
    stop.current = end;
    setLevels([]);
    setSeconds(0);
    setFull(false);
    setRecording(true);
    changed.current = performance.now();
    media.start();
  }

  const limit = max < 60 ? `${max} seconds` : `${max / 60} minutes`;
  const left = Math.max(0, Math.ceil(max - seconds)), warn = max < 60 ? 10 : 30;

  return (
    <div className="recorder">
      <button type="button" className={`record ${recording ? "on" : ""}`} aria-disabled={disabled && !recording}
              onClick={press} onKeyDown={(e) => { if (e.repeat) e.preventDefault(); }}>
        <span className="dot" aria-hidden="true" />
        {recording ? "Stop" : "Start speaking"}
      </button>
      <div className="threads" aria-hidden="true">
        {Array.from({ length: THREADS }, (_, i) => (
          <i key={i} style={{ transform: `scaleY(${Math.max(0.04, levels[i] ?? 0)})` }} />
        ))}
      </div>
      {/* Not announced: a screen reader saying "Listening" would be recorded too. The button says Stop. */}
      <p className="hint">
        {recording ? "Listening. Take your time, pauses are fine."
          : full ? `The recording stopped by itself after ${limit}. Everything before that was kept.`
          : `Press once to start and once to stop. Up to ${limit}.`}
      </p>
      {recording && (left <= warn
        ? <p className="left" aria-hidden="true">{left} {left === 1 ? "second" : "seconds"} left</p>
        : <p className="hint" aria-hidden="true">{clock(seconds)}</p>)}
    </div>
  );
}
