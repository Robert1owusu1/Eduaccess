"use client";
import { createContext, useCallback, useContext, useEffect, useState } from "react";
import { ask, onOwnComputer, type Reading, type Status } from "@/lib/engine";

type State = { status: Status | null; checked: boolean; retry: () => void };
const Engine = createContext<State>({ status: null, checked: false, retry: () => {} });
export const useEngine = () => useContext(Engine);

export function EngineProvider({ children }: { children: React.ReactNode }) {
  const [status, setStatus] = useState<Status | null>(null);
  const [checked, setChecked] = useState(false);
  const retry = useCallback(() => {
    ask<Status>("/status").then(setStatus, () => setStatus(null)).finally(() => setChecked(true));
  }, []);
  useEffect(retry, [retry]);
  return <Engine value={{ status, checked, retry }}>{children}</Engine>;
}

/** Says when the engine is off, or when it is only running the practice model. */
export function EngineNotice() {
  const { status, checked, retry } = useEngine();
  if (!checked) return <p className="notice" role="status">Looking for the speech engine…</p>;
  if (!status && !onOwnComputer(location.hostname))
    return (
      <div className="notice off" role="status">
        <p><strong>This tool does not work on the public website.</strong> Voice recordings are private, so speech is only
          read on the research team&rsquo;s own computer.</p>
        <p><a href="/about">Read about the study</a></p>
      </div>
    );
  if (!status)
    return (
      <div className="notice off" role="status">
        <p><strong>The speech engine is not running on this computer.</strong> Recordings are private, so this page works
          only on the computer where the engine is installed.</p>
        <p>To start it, open a terminal in the <code>research</code> folder and run <code>.venv/bin/python -m pt11.server</code></p>
        <button type="button" className="quiet" onClick={retry}>Check again</button>
      </div>
    );
  if (status.practice)
    return (
      <p className="notice practice" role="status">
        <strong>Practice mode.</strong> This is a very small model with almost no training, used only to test the screens.
        Nothing shown here is a result.
      </p>
    );
  return null;
}

/** What a system wrote. A wrong word has a wavy underline and is also announced in words. */
export function Written({ reading }: { reading: Reading }) {
  if (!reading.words.length) return <p className="written none">Nothing was written</p>;
  return (
    <p className="written">
      {reading.words.map((w, i) => (
        <span key={i}>{i > 0 && " "}{w.right === false ? <mark>{w.word}<span className="sr"> (wrong)</span></mark> : w.word}</span>
      ))}
    </p>
  );
}
