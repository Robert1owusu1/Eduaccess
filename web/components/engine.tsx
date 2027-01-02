"use client";
import Link from "next/link";
import { createContext, useCallback, useContext, useEffect, useState } from "react";
import { ask, onOwnComputer, type Reading, type Status } from "@/lib/engine";

// local: is this page open on our own computer? It is null until the browser has said.
// session: the key of a signed-in profile. It is only in memory, so closing or reloading the page signs out.
type State = {
  status: Status | null; checked: boolean; local: boolean | null; retry: () => void;
  session: string; setSession: (session: string) => void;
};
const Engine = createContext<State>({ status: null, checked: false, local: null, retry: () => {}, session: "", setSession: () => {} });
export const useEngine = () => useContext(Engine);

export function EngineProvider({ children }: { children: React.ReactNode }) {
  const [status, setStatus] = useState<Status | null>(null);
  const [checked, setChecked] = useState(false);
  const [local, setLocal] = useState<boolean | null>(null);
  const [session, setSession] = useState("");
  const retry = useCallback(() => {
    const own = onOwnComputer(location.hostname);
    setLocal(own);
    if (!own) return setChecked(true);
    ask<Status>("/status").then(setStatus, () => setStatus(null)).finally(() => setChecked(true));
  }, []);
  useEffect(retry, [retry]);
  return <Engine value={{ status, checked, local, retry, session, setSession }}>{children}</Engine>;
}

/** Says when the engine is off, or when it is only running the practice model. */
export function EngineNotice() {
  const { status, checked, local, retry } = useEngine();
  if (!checked) return <p className="notice" role="status">Looking for the speech engine…</p>;
  if (!local)
    return (
      <div className="notice off" role="status">
        <p><strong>You cannot use this on the public website.</strong> A voice is private, so recordings are only opened
          on the project&rsquo;s own computer.</p>
        <p><Link className="button" href="/results">See the results instead</Link></p>
      </div>
    );
  if (!status)
    return (
      <div className="notice off" role="status">
        <p><strong>The speech engine is not running on this computer.</strong> Recordings are private, so this page works
          only on the computer where the engine is installed.</p>
        <p>To start it, open a terminal in the <code>research</code> folder and run <code>.venv\Scripts\python -m pt11.server</code> on Windows,
          or <code>.venv/bin/python -m pt11.server</code> on Linux.</p>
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
