"use client";
import { useCallback, useEffect, useRef, useState } from "react";
import { pickVoice } from "@/lib/talk";

/** Reads words aloud with a voice installed on this device. `ready` is null until the browser has listed its voices. */
export function useSpeak(onProblem: (message: string) => void) {
  const [voice, setVoice] = useState<SpeechSynthesisVoice | null>(null);
  const [ready, setReady] = useState<boolean | null>(null);
  const [speaking, setSpeaking] = useState(false);
  const current = useRef<SpeechSynthesisUtterance | null>(null); // kept here, or Chrome can drop it before it ends

  useEffect(() => {
    const synth = window.speechSynthesis;
    if (!synth) return setReady(false);
    const look = () => {
      const found = pickVoice(synth.getVoices());
      setVoice(found);
      setReady(!!found);
    };
    // Some browsers list their voices late, so an empty list is not yet a "no".
    if (synth.getVoices().length) look();
    const late = setTimeout(look, 2000);
    synth.addEventListener("voiceschanged", look);
    return () => {
      clearTimeout(late);
      synth.removeEventListener("voiceschanged", look);
      current.current = null;
      synth.cancel();
    };
  }, []);

  const stop = useCallback(() => {
    current.current = null;
    window.speechSynthesis?.cancel();
    setSpeaking(false);
  }, []);

  const speak = useCallback((text: string) => {
    if (!voice || !text) return;
    stop();
    const u = new SpeechSynthesisUtterance(text);
    u.voice = voice;
    u.lang = voice.lang;
    u.rate = 0.9;
    const ended = (failed: boolean) => {
      if (current.current !== u) return; // stopped on purpose, or replaced by newer words
      current.current = null;
      setSpeaking(false);
      if (failed) onProblem("The words could not be read aloud. Show them on the screen instead.");
    };
    u.onend = () => ended(false);
    u.onerror = () => ended(true);
    current.current = u;
    setSpeaking(true);
    window.speechSynthesis.speak(u);
  }, [voice, stop, onProblem]);

  return { ready, speaking, speak, stop };
}
