import type { Metadata } from "next";
import Link from "next/link";
import { Cloth, StripRow } from "@/components/cloth";
import { PARTS, STATE_LABEL, UPDATED } from "@/lib/content";
import { average, helped, one } from "@/lib/results";

export const metadata: Metadata = { alternates: { canonical: "/" } };

export default function Home() {
  return (
    <>
      <section className="hero">
        <div className="wrap">
          <div className="hero-text">
            <h1>Can a computer learn to understand your voice?</h1>
            <p className="lede">
              Cerebral palsy can make speech hard for other people, and phones, to follow. The person still knows exactly
              what they want to say. This student project in Ghana tests whether speech recognition does better when it
              learns one person’s voice.
            </p>
            <p className="actions">
              <Link className="button" href="/results">See what we found</Link>
              <Link className="plain" href="/taking-part">What taking part would mean</Link>
            </p>
            <p className="hero-note">We are not recording anyone yet. The study needs ethics approval first.</p>
          </div>
        </div>
        <Cloth />
      </section>

      <section className="wrap heard" aria-labelledby="heard">
        <h2 id="heard">The same words, understood two ways</h2>
        <dl>
          <div className="said"><dt>The person says</dt><dd>“I need water.”</dd></div>
          <div><dt>A general system writes</dt><dd>“I <mark>knee daughter</mark>.”</dd></div>
          <div><dt>We hope a system that knows their voice writes</dt><dd>“I need water.”</dd></div>
        </dl>
        <p className="caption">This is a made-up example to explain the idea. It is not a result from the study.</p>
      </section>

      <section className="wrap split" aria-labelledby="found">
        <h2 id="found">What we have found so far</h2>
        <div className="prose">
          <p className="finding">Learning one person’s voice clearly helped {helped} of eight speakers.</p>
          <p>
            On average, the general system got {one(average("A"))} of words wrong. After learning each person’s voice, it
            got {one(average("C"))} wrong. That is much better, but still too many mistakes to depend on.
          </p>
          <p>
            These speakers are from an existing collection of recordings. No one in Ghana has been recorded yet.
          </p>
          <p><Link href="/results">See the result for each speaker</Link></p>
        </div>
      </section>

      <section className="wrap split" aria-labelledby="why">
        <h2 id="why">Why speech recognition gets it wrong</h2>
        <div className="prose">
          <p>
            Dysarthria means the muscles used for speaking are weak or hard to control. Speech may sound slurred, slow,
            strained or uneven. Cerebral palsy is one of its most common causes.
          </p>
          <p>
            Most speech recognition has learned mainly from typical speech, so it often fails the people who could use it
            most. Someone who finds typing difficult could use it to write messages, control a phone, or be understood by
            a stranger.
          </p>
          <p>
            When it writes the wrong words, the mistake belongs to the system and not to the speaker.
          </p>
        </div>
      </section>

      <section className="band" id="how" aria-labelledby="how-title">
        <div className="wrap split">
          <h2 id="how-title">How the study works</h2>
          <ol className="steps">
            <li><h3>Start with a general system</h3><p>It has never heard the person before. We count how many words it gets wrong.</p></li>
            <li><h3>Let it learn one voice</h3><p>It learns from recordings of that person reading short phrases.</p></li>
            <li><h3>Test it on new phrases</h3><p>These are phrases it was never taught, so it cannot simply remember the answers.</p></li>
          </ol>
        </div>
      </section>

      <section className="wrap progress" aria-labelledby="progress">
        <h2 id="progress">How far the study has come</h2>
        <p className="intro">
          The cloth at the top of this page is made of these six strips. Woven cloth is finished work, and loose threads
          are still to do. Last updated {UPDATED}.
        </p>
        <ul>
          {PARTS.map((p, i) => (
            <li key={p.title}>
              <StripRow index={i} state={p.state} />
              <div><h3>{p.title}</h3><p>{p.text}</p></div>
              <p className={`state ${p.state}`}>{STATE_LABEL[p.state]}</p>
            </li>
          ))}
        </ul>
      </section>

      <section className="wrap split" aria-labelledby="promise">
        <h2 id="promise">What we can and cannot promise</h2>
        <div className="prose">
          <p>
            This is research. It is not a treatment, a phone app or a service you can sign up for, and it may not lead to
            one.
          </p>
          <p>
            Learning a person’s voice may help a lot, a little, or not at all. We will report what happened for every
            speaker, including anyone it did not help.
          </p>
          <p><Link href="/taking-part">Read what taking part would mean</Link></p>
          <p><Link href="/research">Read the research in more detail</Link></p>
        </div>
      </section>
    </>
  );
}
