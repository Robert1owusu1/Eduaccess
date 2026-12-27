"use client";
import { useEffect, useRef, useState } from "react";
import { MAX_SECONDS } from "@/lib/wav";

const THREADS = 96;

type Props = { disabled: boolean; onSound: (sound: Blob) => void; onProblem: (message: string) => void };

/** One large button: press to start, press again to stop. The voice is drawn as threads while recording. */
export function Recorder({ disabled, onSound, onProblem }: Props) {
  const [recording, setRecording] = useState(false);
  const [seconds, setSeconds] = useState(0);
  const [levels, setLevels] = useState<number[]>([]);
  const stop = useRef<(() => void) | null>(null);
  const gone = useRef(false);
  useEffect(() => {
    gone.current = false;
    return () => {
      gone.current = true;
      stop.current?.();
    };
  }, []);

  async function start() {
    onProblem("");
    let stream: MediaStream;
    try {
      stream = await navigator.mediaDevices.getUserMedia({ audio: true });
    } catch {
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
    const began = performance.now();
    const timer = setInterval(() => {
      meter.getFloatTimeDomainData(wave);
      const loud = Math.sqrt(wave.reduce((s, x) => s + x * x, 0) / wave.length);
      setLevels((l) => [...l, Math.min(1, loud * 6)].slice(-THREADS));
      const s = (performance.now() - began) / 1000;
      setSeconds(s);
      if (s >= MAX_SECONDS - 0.2) stop.current?.();
    }, 100);
    media.ondataavailable = (e) => parts.push(e.data);
    media.onstop = () => {
      clearInterval(timer);
      stream.getTracks().forEach((t) => t.stop());
      void context.close();
      stop.current = null;
      if (gone.current) return;
      setRecording(false);
      onSound(new Blob(parts, { type: media.mimeType }));
    };
    stop.current = () => media.state === "recording" && media.stop();
    setLevels([]);
    setSeconds(0);
    setRecording(true);
    media.start();
  }

  return (
    <div className="recorder">
      <button type="button" className={`record ${recording ? "on" : ""}`} disabled={disabled}
              onClick={() => (recording ? stop.current?.() : void start())}>
        <span className="dot" aria-hidden="true" />
        {recording ? "Stop" : "Start speaking"}
      </button>
      <div className="threads" aria-hidden="true">
        {Array.from({ length: THREADS }, (_, i) => (
          <i key={i} style={{ transform: `scaleY(${Math.max(0.04, levels[i] ?? 0)})` }} />
        ))}
      </div>
      <p className="hint" role="status">
        {recording ? "Listening. Take your time." : `Press once to start and once to stop. Up to ${MAX_SECONDS} seconds.`}
      </p>
      {recording && <p className="hint" aria-hidden="true">{seconds.toFixed(0)} seconds</p>}
    </div>
  );
}
