import type { Metadata } from "next";
import Link from "next/link";

export const metadata: Metadata = { title: "Taking part" };

export default function TakingPart() {
  return (
    <>
      <div className="page-head"><div className="wrap">
        <h1>What taking part would mean</h1>
        <p className="lede">
          The study is not open. Nobody will be asked to take part or be recorded until the university has given ethics
          approval. This page explains the plan, and the plan may change.
        </p>
      </div></div>
      <article className="wrap doc">
        <section><h2>Who it would be for</h2><div className="prose">
          <p>We plan to work with three to five people in Ghana who:</p>
          <ul>
            <li>are 18 or older</li>
            <li>have cerebral palsy that affects their speech</li>
            <li>can take part in English</li>
          </ul>
          <p>
            Two or three people without a speech difficulty would read the same phrases. This helps us tell the effect of
            a Ghanaian accent from the effect of dysarthria.
          </p>
        </div></section>
        <section><h2>What you would do</h2><div className="prose">
          <p>
            You would read 150 to 200 short phrases aloud, spread over several short sessions. They would cover everyday
            needs, and Ghanaian names and places.
          </p>
          <p>Speaking for a long time can be tiring, so there would be breaks.</p>
        </div></section>
        <section><h2>Your choice, one question at a time</h2><div className="prose">
          <p>The study would be explained in plain language, and read aloud if you want. You would answer separately about:</p>
          <ul>
            <li>being recorded</li>
            <li>having your recordings stored</li>
            <li>having them used for this research</li>
            <li>having them played to people in a listening test</li>
          </ul>
          <p>
            You could say no to the listening test and still take part in the rest. A speech difficulty does not mean you
            cannot decide for yourself.
          </p>
        </div></section>
        <section><h2>Stopping</h2><div className="prose">
          <p>
            You could stop at any time and would not have to give a reason. The consent form would tell you how to have
            your recordings deleted. It would also say from which point they can no longer be taken out of finished
            results.
          </p>
        </div></section>
        <section><h2>Your voice and your name</h2><div className="prose">
          <p>
            Recordings would be stored under a code, and your name would be kept somewhere else. But a voice can identify
            a person even without a name, so your recordings would not be shared publicly unless you agreed to that
            specifically.
          </p>
          <p>Your information would be handled in line with Ghana’s Data Protection Act, 2012 (Act 843).</p>
        </div></section>
        <section><h2>For family and friends</h2><div className="prose">
          <p>
            A person may bring someone they trust. The decision to take part, or to stop, stays with the person whose voice
            is being recorded.
          </p>
        </div></section>
        <section><h2>What you should not expect</h2><div className="prose">
          <p>
            We cannot promise that the study would help you directly. It would not give you an app to keep, and it is not
            speech therapy.
          </p>
          <p><Link href="/about#progress">See how far the study has come</Link></p>
        </div></section>
      </article>
    </>
  );
}
