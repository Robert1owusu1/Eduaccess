import type { Metadata } from "next";
import Link from "next/link";
import { QUESTIONS, STUDIES, SYSTEMS } from "@/lib/content";

export const metadata: Metadata = { title: "The research" };

export default function Research() {
  return (
    <>
      <div className="page-head"><div className="wrap">
        <h1>The research in more detail</h1>
        <p className="lede">
          The aim is to measure how far adapting to one speaker improves the recognition of English speech affected by
          cerebral palsy dysarthria, compared with a general system. The tests on public recordings are finished. No one in Ghana has been recorded yet.
        </p>
      </div></div>
      <article className="wrap doc">
        <section><h2>Six questions</h2>
          <ol className="questions prose">{QUESTIONS.map((q) => <li key={q}>{q}</li>)}</ol>
        </section>
        <section><h2>Four systems, one test</h2><div>
          <p className="prose">Every system is tested on exactly the same recordings.</p>
          <table className="stack">
            <thead><tr><th scope="col">System</th><th scope="col">What it learns from</th><th scope="col">What it shows</th></tr></thead>
            <tbody>{SYSTEMS.map((s) => (
              <tr key={s.name}><th scope="row">{s.name}</th><td data-label="Learns from">{s.learns}</td><td data-label="Shows">{s.shows}</td></tr>
            ))}</tbody>
          </table>
        </div></section>
        <section><h2>Keeping the test fair</h2><div className="prose"><ul>
          <li>Test phrases are set aside for every speaker, and no system learns from them.</li>
          <li>Settings are chosen on separate recordings, never on the test.</li>
          <li>The main measure is word error rate: the share of words a system gets wrong. Lower is better.</li>
          <li>Each person’s result is shown on its own, with a range that shows how uncertain it is.</li>
        </ul></div></section>
        <section><h2>The recordings</h2><div className="prose">
          <p>
            The first part uses TORGO, an existing research collection of English speech. It has eight speakers with
            cerebral palsy or ALS, and seven without dysarthria. The main analysis is planned for speakers with cerebral
            palsy only, but we have not yet been able to confirm each speaker’s diagnosis from an official source.
          </p>
          <p>The second part would record a small group of adults in Ghana, after ethics approval.</p>
        </div></section>
        <section><h2>What we have found so far</h2><div className="prose">
          <p>
            These results come from the eight TORGO speakers with dysarthria. Their diagnoses are not confirmed yet, so the
            results are not for cerebral palsy alone.
          </p>
          <ul>
            <li>The general system got 65.1% of words wrong on average.</li>
            <li>After learning each person’s voice, the average fell to 37.7%. That is still too many mistakes to rely on.</li>
            <li>Personalisation clearly helped seven of the eight speakers. It did not help one speaker, whose speech the
              general system already read well.</li>
            <li>Learning from other people with dysarthria first did not help. The average was 42.0%, but this evidence is weak.</li>
            <li>About five minutes of speech gave most of the improvement.</li>
          </ul>
          <p><Link href="/results">See the results for each speaker</Link></p>
        </div></section>
        <section><h2>What others have found</h2><div>
          <p className="prose">
            These are results from published studies, not ours. Their speakers and methods differ, so the figures cannot be
            compared directly.
          </p>
          <table className="stack">
            <thead><tr><th scope="col">Study</th><th scope="col">Speakers</th><th scope="col">Main finding</th><th scope="col">What it leaves open</th></tr></thead>
            <tbody>{STUDIES.map((s) => (
              <tr key={s.study}>
                <th scope="row"><a href={s.href}>{s.study}</a></th>
                <td data-label="Speakers">{s.who}</td><td data-label="Found">{s.found}</td><td data-label="Leaves open">{s.open}</td>
              </tr>
            ))}</tbody>
          </table>
        </div></section>
        <section><h2>Limits</h2><div className="prose"><ul>
          <li>There are few speakers, so the findings will describe these people and not everyone with dysarthria.</li>
          <li>Reading short phrases is easier for a system than everyday conversation.</li>
          <li>Accent and impairment are hard to separate.</li>
          <li>The study covers English only. Akan and other Ghanaian languages are outside it.</li>
        </ul></div></section>
      </article>
    </>
  );
}
