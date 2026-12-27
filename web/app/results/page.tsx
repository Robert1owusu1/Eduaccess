import type { Metadata } from "next";
import Link from "next/link";
import { SYSTEM_LABEL } from "@/lib/engine";
import { amount, AMOUNTS, average, AVERAGE_OF_7, helped, one, pct, score, speakers, type System, verdict } from "@/lib/results";

export const metadata: Metadata = { title: "Results" };

const SYSTEMS: System[] = ["A", "B", "C", "D"];
const VERDICT: Record<string, string> = { "fewer errors": "Helped", "more errors": "Made it worse", "not clear": "No clear change" };
const TOP = Math.max(...speakers.flatMap((s) => [score("A", s).wer, score("C", s).wer]));

function Bar({ system, speaker }: { system: "A" | "C"; speaker: string }) {
  const x = score(system, speaker).wer;
  return (
    <span className="pair-bar">
      <span className={`bar ${system}`} style={{ width: `${(x / TOP) * 82}%` }} aria-hidden="true" />
      <span className="sr">{system === "A" ? "General" : "Personalised"} </span>
      <b>{pct(x)}</b>
    </span>
  );
}

export default function Results() {
  return (
    <>
      <div className="page-head"><div className="wrap">
        <h1>Learning one voice helped {helped} of eight speakers</h1>
        <p className="lede">
          On average, words written wrongly fell from {one(average("A"))} to {one(average("C"))}. One speaker, whom the
          general system already understood well, did not benefit.
        </p>
      </div></div>
      <div className="wrap findings">
        <section aria-labelledby="each">
          <h2 id="each">Before and after, for each speaker</h2>
          <p className="intro">
            The bars show the share of words written wrongly, so shorter is better. Speakers who were hardest for the
            general system come first.
          </p>
          <p className="key" aria-hidden="true">
            <span><i className="A" /> General system</span><span><i className="C" /> Personalised system</span>
          </p>
          <table className="pairs">
            <thead className="sr"><tr><th scope="col">Speaker</th><th scope="col">Words written wrongly</th><th scope="col">Did it help?</th></tr></thead>
            <tbody>
              {speakers.map((s) => (
                <tr key={s}>
                  <th scope="row">Speaker {s}</th>
                  <td><Bar system="A" speaker={s} /><Bar system="C" speaker={s} /></td>
                  <td className={`verdict ${verdict(s) === "fewer errors" ? "yes" : ""}`}>{VERDICT[verdict(s)]}</td>
                </tr>
              ))}
            </tbody>
          </table>
          <p className="caption">
            Speaker M04 is above 100% because a system can also add words that nobody said. “Helped” means the improvement
            is larger than chance could easily explain.
          </p>
          <details>
            <summary>Exact numbers for all four systems</summary>
            <p className="intro">
              Word error rate, with the 95% range below it. The true value could reasonably be anywhere in that range.{" "}
              <Link href="/research">What the four systems are</Link>
            </p>
            <div className="scroll" tabIndex={0} role="region" aria-label="Exact numbers for all four systems">
              <table className="numbers">
                <thead><tr><th scope="col">Speaker</th>{SYSTEMS.map((s) => <th scope="col" key={s}>{s}. {SYSTEM_LABEL[s]}</th>)}</tr></thead>
                <tbody>
                  {[...speakers, "average of speakers"].map((s) => (
                    <tr key={s}>
                      <th scope="row">{s === "average of speakers" ? "Average" : s}</th>
                      {SYSTEMS.map((y) => {
                        const r = score(y, s);
                        return <td key={y}>{one(r.wer)}<small>{pct(r.wer_low)} to {pct(r.wer_high)}</small></td>;
                      })}
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
          </details>
        </section>

        <section aria-labelledby="amount">
          <h2 id="amount">About five minutes of speech is a good target</h2>
          <p className="intro">
            Recording can be tiring, so we tested how little is enough. Each number is the share of words written wrongly after
            the system learned from that many minutes. Shaded numbers are clearly better than the general system.
          </p>
          <table className="minutes">
            <thead>
              <tr><td /><th scope="colgroup" colSpan={AMOUNTS.length}>Minutes of speech</th></tr>
              <tr><th scope="col">Speaker</th>{AMOUNTS.map((a) => <th scope="col" key={a}>{a === "all" ? "All" : a}</th>)}</tr>
            </thead>
            <tbody>
              {[...speakers, AVERAGE_OF_7].map((s) => (
                <tr key={s}>
                  <th scope="row">{s === AVERAGE_OF_7 ? "Average" : s}</th>
                  {AMOUNTS.map((a) => {
                    const r = amount(s, a);
                    const better = r?.verdict === "fewer errors";
                    return <td key={a}>{r ? <span className={better ? "better" : ""}>{pct(r.wer)}{better && <span className="sr"> (clearly better)</span>}</span>
                      : <span className="gap">–<span className="sr"> not enough recordings</span></span>}</td>;
                  })}
                </tr>
              ))}
            </tbody>
          </table>
          <p className="caption">
            Speaker F01 had less than three minutes of speech, so F01 is not in the average. “All” is a different amount for each speaker.
          </p>
        </section>

        <section aria-labelledby="care">
          <h2 id="care">Read these results with care</h2>
          <div className="prose"><ul>
            <li>The recordings come from TORGO, an existing collection. No one in Ghana has been recorded yet.</li>
            <li>We have not confirmed each speaker’s diagnosis, so these are not results for cerebral palsy alone.</li>
            <li>Eight speakers are too few to say what would happen for everyone.</li>
            <li>The speakers read short phrases. Everyday conversation would be harder.</li>
            <li>The personalised system still gets more than one word in three wrong on average.</li>
          </ul>
          <p><Link href="/research">Read how the test was kept fair</Link></p></div>
        </section>
      </div>
    </>
  );
}
