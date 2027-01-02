"use client";
import { useEffect, useRef, useState } from "react";
import { EngineNotice, useEngine } from "@/components/engine";
import { useSpeak } from "@/components/speak";
import { EngineError } from "@/lib/engine";
import { allNo, type Answers, complete, type Consent, getConsent, people, pinProblem, type Profile, refused } from "@/lib/people";

type Started = Profile & { session: string };
type View = "start" | "join" | "sign-in" | "stopped" | "mine" | "change";

export default function ProfilePage() {
  const { status, local, session, setSession } = useEngine();
  const [consent, setConsent] = useState<Consent | null>(null);
  const [profile, setProfile] = useState<Profile | null>(null);
  const [view, setView] = useState<View>("start");
  const [isNew, setIsNew] = useState(false);
  const [busy, setBusy] = useState(false);
  const [problem, setProblem] = useState("");
  const heading = useRef<HTMLHeadingElement>(null);
  const working = useRef(false); // `busy` changes a moment too late to stop a double press
  const [moves, setMoves] = useState(0); // 0: the page has just opened, so do not take the focus

  useEffect(() => {
    if (status) getConsent().then(setConsent, (e) => setProblem(e instanceof EngineError ? e.message : "The explanation could not be loaded."));
  }, [status]);
  useEffect(() => {
    if (!session || profile) return;
    people<Profile>("me", { session }).then((p) => { setProfile(p); setView("mine"); }, () => setSession(""));
  }, [session, profile, setSession]);
  useEffect(() => {
    if (moves) heading.current?.focus();
  }, [moves]);

  function go(next: View) {
    setMoves((n) => n + 1);
    setProblem("");
    setView(next);
  }

  /** Runs one request. The problem is shown on the same screen, so nothing that was filled in is lost. */
  async function run(work: () => Promise<void>) {
    if (working.current) return;
    working.current = true;
    setBusy(true);
    setProblem("");
    try {
      await work();
    } catch (e) {
      if (e instanceof EngineError && e.signedOut) {
        setSession("");
        setProfile(null);
        go("sign-in");
      }
      setProblem(e instanceof EngineError ? e.message : "Something went wrong. Try again.");
    } finally {
      working.current = false;
      setBusy(false);
    }
  }

  function enter({ session: key, ...mine }: Started, fresh: boolean) {
    setProfile(mine);
    setSession(key);
    setIsNew(fresh);
    go("mine");
  }
  const answer = (answers: Answers) => run(async () => {
    setProfile(await people<Profile>("answer", { session, version: consent!.version, answers }));
    setIsNew(false);
    go("mine");
  });
  const signOut = () => run(async () => {
    await people("sign-out", { session });
    setSession("");
    setProfile(null);
    go("start");
  });

  const shared = { heading, busy, problem, onProblem: setProblem };
  return (
    <div className="tool wrap">
      <h1>Your profile</h1>
      <EngineNotice />
      {local && consent?.practice && (
        <p className="notice practice" role="note">
          <strong>Practice only.</strong> The study is not approved yet. Use made-up answers, and do not make a profile for a
          real person. The wording is a draft.
        </p>
      )}
      {local && !consent && problem && <p className="problem" role="alert">{problem}</p>}
      {local && consent && (
        <div className="profile">
          {view === "start" && (
            <section className="step" aria-labelledby="step">
              <h2 id="step" ref={heading} tabIndex={-1}>Do you have a profile?</h2>
              <p>A profile lets the system learn your voice. First we explain everything, and then you decide. You can use Talk without a profile.</p>
              <div className="row">
                <button type="button" className="button" onClick={() => go("join")}>No, tell me more</button>
                <button type="button" className="quiet" onClick={() => go("sign-in")}>Yes, sign in</button>
              </div>
            </section>
          )}
          {view === "join" && (
            <Join {...shared} consent={consent} onStop={() => go("stopped")}
                  onDone={(answers, pin) => run(async () => enter(await people<Started>("create", { practice: consent.practice, version: consent.version, adult: true, answers, pin }), true))} />
          )}
          {view === "stopped" && (
            <section className="step" aria-labelledby="step">
              <h2 id="step" ref={heading} tabIndex={-1}>That is fine</h2>
              <p>Nothing was saved. You do not have to give a reason. You can come back at any time.</p>
              <div className="row"><button type="button" className="quiet" onClick={() => go("start")}>Back to the start</button></div>
            </section>
          )}
          {view === "sign-in" && <SignIn {...shared} onBack={() => go("start")} onDone={(code, pin) => run(async () => enter(await people<Started>("sign-in", { code, pin }), false))} />}
          {view === "mine" && profile && (
            <Mine {...shared} profile={profile} consent={consent} isNew={isNew} onChange={() => go("change")}
                  onStop={() => answer(allNo(consent.questions))} onSignOut={signOut} />
          )}
          {view === "change" && profile && <Change {...shared} profile={profile} consent={consent} onSave={answer} onBack={() => go("mine")} />}
        </div>
      )}
    </div>
  );
}

type Shared = { heading: React.RefObject<HTMLHeadingElement | null>; busy: boolean; problem: string; onProblem: (message: string) => void };

/** Reads the screen aloud with a voice on this device. Remounted for each step, which also stops the voice. */
function Listen({ text, onProblem }: { text: string; onProblem: (message: string) => void }) {
  const { ready, speaking, speak, stop } = useSpeak(onProblem);
  if (!ready) return null;
  return <button type="button" className="quiet" onClick={() => (speaking ? stop() : speak(text))}>{speaking ? "Stop the voice" : "Read this to me"}</button>;
}

function YesNo({ name, text, value, onPick }: { name: string; text: string; value: boolean | undefined; onPick: (yes: boolean) => void }) {
  return (
    <fieldset className="yes-no">
      <legend>{text}</legend>
      {[true, false].map((yes) => (
        <label className="choice" key={String(yes)}>
          <input type="radio" name={name} checked={value === yes} onChange={() => onPick(yes)} />
          <span>{yes ? "Yes" : "No"}</span>
        </label>
      ))}
    </fieldset>
  );
}

/** Numbers only. Not a password box, or the browser would offer to save the PIN, and some browsers copy those online. */
function Pin({ label, value, onChange }: { label: string; value: string; onChange: (pin: string) => void }) {
  const [shown, setShown] = useState(false);
  return (
    <div className="pin">
      <label className="field">
        {label}
        <input type="text" className={shown ? "" : "hidden-pin"} inputMode="numeric" autoComplete="off" spellCheck={false} maxLength={12}
               value={value} onChange={(e) => onChange(e.target.value.replace(/[^0-9]/g, ""))} />
      </label>
      <button type="button" className="quiet" aria-pressed={shown} onClick={() => setShown(!shown)}>{shown ? "Hide the PIN" : "Show the PIN"}</button>
    </div>
  );
}

/** The explanation, then one question at a time. Nothing leaves this screen until the last button is pressed. */
function Join({ heading, busy, problem, onProblem, consent, onStop, onDone }: Shared & {
  consent: Consent; onStop: () => void; onDone: (answers: Answers, pin: string) => void;
}) {
  const [step, setStep] = useState(0);
  const [adult, setAdult] = useState<boolean>();
  const [answers, setAnswers] = useState<Answers>({});
  const [pin, setPin] = useState("");
  const { about, questions } = consent;
  const ask = about.length + 1; // the first question after the age question
  const pinStep = ask + questions.length, last = pinStep + 1;
  const question = questions[step - ask];
  const no = refused(questions, answers);

  useEffect(() => {
    if (step) heading.current?.focus();
  }, [step, heading]);

  const to = (next: number) => { onProblem(""); setStep(next); };
  function next() {
    if (step === about.length && adult === undefined) return onProblem("Choose yes or no.");
    if (question && answers[question.id] === undefined) return onProblem("Choose yes or no.");
    if (step === pinStep && pinProblem(pin)) return onProblem(pinProblem(pin));
    to(step + 1);
  }

  const title = about[step]?.title ?? (step === about.length ? "Your age" : question?.title ?? (step === pinStep ? "Choose a PIN" : "Check your answers"));
  const spoken = about[step]?.text ?? (step === about.length ? consent.adult : question?.text
    ?? (step === pinStep ? "Choose a PIN with 6 to 12 numbers. It keeps other people out of your profile."
      : `You said: ${questions.map((q) => `${q.title}, ${answers[q.id] ? "yes" : "no"}`).join(". ")}. If this is right, press I agree.`));
  const notAdult = step === about.length && adult === false;
  const cannot = question?.needed && answers[question.id] === false;

  return (
    <form className="step" aria-labelledby="step" onSubmit={(e) => { e.preventDefault(); if (step === last) onDone(answers, pin); else if (!notAdult && !cannot) next(); }}>
      <p className="hint">Step {step + 1} of {last + 1}</p>
      <h2 id="step" ref={heading} tabIndex={-1}>{title}</h2>
      {about[step] && <p>{about[step].text}</p>}
      {step === about.length && <YesNo name="adult" text={consent.adult} value={adult} onPick={(y) => { onProblem(""); setAdult(y); }} />}
      {question && <YesNo key={question.id} name={question.id} text={question.text} value={answers[question.id]}
                          onPick={(y) => { onProblem(""); setAnswers({ ...answers, [question.id]: y }); }} />}
      {question && !question.needed && <p className="hint">You can say no to this and still use the system.</p>}
      {step === pinStep && (
        <>
          <p>It keeps other people out of your profile. Use 6 to 12 numbers, and not your birthday.</p>
          <Pin label="Your new PIN" value={pin} onChange={setPin} />
        </>
      )}
      {step === last && <><p>Is this right? You can change any of these answers later.</p><Given consent={consent} answers={answers} /></>}
      <div role="status">
        {notAdult && <p>Thank you. Only adults aged 18 or older can take part, so you cannot make a profile. Nothing was saved.</p>}
        {cannot && <p>That is fine. The system cannot learn your voice without this, so you would not need a profile. You can change your answer or stop here. Nothing was saved.</p>}
      </div>
      {problem && <p className="problem" role="alert">{problem}</p>}
      <div className="row">
        {!notAdult && !cannot && <button type="submit" className="button" disabled={busy || (step === last && !!no.length)}>{step === last ? (busy ? "Saving…" : "I agree") : "Next"}</button>}
        {step > 0 && <button type="button" className="quiet" disabled={busy} onClick={() => to(step - 1)}>Back</button>}
        <Listen key={step} text={`${title}. ${spoken}`} onProblem={onProblem} />
        <button type="button" className="quiet" disabled={busy} onClick={onStop}>{notAdult || cannot ? "Stop here" : "I do not want to take part"}</button>
      </div>
    </form>
  );
}

function Given({ consent, answers }: { consent: Consent; answers: Answers }) {
  return (
    <dl className="given">
      {consent.questions.map((q) => (
        <div key={q.id}><dt>{q.text}</dt><dd>{answers[q.id] ? "Yes" : "No"}</dd></div>
      ))}
    </dl>
  );
}

function SignIn({ heading, busy, problem, onBack, onDone }: Shared & { onBack: () => void; onDone: (code: string, pin: string) => void }) {
  const [code, setCode] = useState("");
  const [pin, setPin] = useState("");
  return (
    <form className="step" aria-labelledby="step" onSubmit={(e) => { e.preventDefault(); if (code.trim() && pin) onDone(code, pin); }}>
      <h2 id="step" ref={heading} tabIndex={-1}>Sign in</h2>
      <label className="field">
        Your code <span>It looks like TEST01.</span>
        <input type="text" value={code} maxLength={10} autoComplete="off" autoCapitalize="characters" spellCheck={false} onChange={(e) => setCode(e.target.value)} />
      </label>
      <Pin label="Your PIN" value={pin} onChange={setPin} />
      {problem && <p className="problem" role="alert">{problem}</p>}
      <div className="row">
        <button type="submit" className="button" disabled={busy || !code.trim() || !pin}>{busy ? "Signing in…" : "Sign in"}</button>
        <button type="button" className="quiet" disabled={busy} onClick={onBack}>Back</button>
      </div>
      <p className="hint">If you forgot your PIN, ask the researcher for a new one.</p>
    </form>
  );
}

function Mine({ heading, busy, problem, profile, consent, isNew, onChange, onStop, onSignOut }: Shared & {
  profile: Profile; consent: Consent; isNew: boolean; onChange: () => void; onStop: () => void; onSignOut: () => void;
}) {
  const [sure, setSure] = useState(false);
  const ask = useRef<HTMLParagraphElement>(null);
  const agreed = Object.values(profile.answers).some(Boolean);
  useEffect(() => {
    if (sure) ask.current?.focus();
  }, [sure]);
  return (
    <section className="step" aria-labelledby="step">
      <h2 id="step" ref={heading} tabIndex={-1}>{isNew ? "Your profile is ready" : agreed ? "Your answers" : "You have stopped taking part"}</h2>
      <p>{isNew ? "Write this code down. You need it, and your PIN, to sign in:" : "Your code is:"}</p>
      <p className="code">{profile.code}</p>
      <p role="status">{profile.why_not_record || "You may be recorded, because you agreed to it. You can change that at any time."}</p>
      <Given consent={consent} answers={profile.answers} />
      <p className="hint">Answered on {new Date(profile.when).toLocaleDateString("en-GB", { day: "numeric", month: "long", year: "numeric" })}.</p>
      {problem && <p className="problem" role="alert">{problem}</p>}
      {sure ? (
        <div className="sure">
          <p ref={ask} tabIndex={-1}><strong>Stop taking part?</strong> All your answers become no, and nothing more can be recorded. You do not have to give a reason.</p>
          <div className="row">
            <button type="button" className="button" disabled={busy} onClick={() => { setSure(false); onStop(); }}>Yes, stop</button>
            <button type="button" className="quiet" disabled={busy} onClick={() => { setSure(false); heading.current?.focus(); }}>No, go back</button>
          </div>
        </div>
      ) : (
        <div className="row">
          <button type="button" className="quiet" disabled={busy} onClick={onChange}>Change my answers</button>
          {agreed && <button type="button" className="quiet" disabled={busy} onClick={() => setSure(true)}>Stop taking part</button>}
          <button type="button" className="quiet" disabled={busy} onClick={onSignOut}>Sign out</button>
        </div>
      )}
      <p className="hint">You are signed out when you close or reload this page, or after 30 minutes without use.</p>
    </section>
  );
}

function Change({ heading, busy, problem, onProblem, profile, consent, onSave, onBack }: Shared & {
  profile: Profile; consent: Consent; onSave: (answers: Answers) => void; onBack: () => void;
}) {
  const [answers, setAnswers] = useState<Answers>(profile.answers);
  return (
    <form className="step" aria-labelledby="step" onSubmit={(e) => { e.preventDefault(); if (complete(consent.questions, answers)) onSave(answers); }}>
      <h2 id="step" ref={heading} tabIndex={-1}>Change your answers</h2>
      <p>You can say no to any of these. Without the first two, nothing can be recorded.</p>
      <details open={profile.outdated}>
        <summary>Read the explanation again</summary>
        {consent.about.map((a) => <div className="again-text" key={a.title}><h3>{a.title}</h3><p>{a.text}</p></div>)}
      </details>
      {consent.questions.map((q) => <YesNo key={q.id} name={q.id} text={q.text} value={answers[q.id]} onPick={(y) => setAnswers({ ...answers, [q.id]: y })} />)}
      {problem && <p className="problem" role="alert">{problem}</p>}
      <div className="row">
        <button type="submit" className="button" disabled={busy}>{busy ? "Saving…" : "Save my answers"}</button>
        <button type="button" className="quiet" disabled={busy} onClick={onBack}>Back without saving</button>
        <Listen text={consent.questions.map((q) => q.text).join(" ")} onProblem={onProblem} />
      </div>
    </form>
  );
}
