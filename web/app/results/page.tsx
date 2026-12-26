"use client";
import { useEffect, useState } from "react";
import { EngineNotice, useEngine } from "@/components/engine";
import { ask, type Results, SYSTEM_LABEL, type SystemName } from "@/lib/engine";

const pct = (x: string | undefined) => `${Math.round(Number(x) * 100)}%`;
const VERDICT: Record<string, string> = { "fewer errors": "Helped", "more errors": "Made it worse", "not clear": "Not clear" };

export default function ResultsPage() {
  const { status } = useEngine();
  const [data, setData] = useState<Results | null>(null);
  const [problem, setProblem] = useState("");
  useEffect(() => {
    if (status) ask<Results>("/results").then(setData, (e: Error) => setProblem(e.message));
  }, [status]);

  const rows = (data?.systems ?? []).filter((r) => !r.speaker!.startsWith("average without"));
  const speakers = [...new Set(rows.map((r) => r.speaker!))];
  const top = Math.max(1, ...rows.map((r) => Number(r.wer_high)));
  const amounts = (data?.minutes ?? []).filter((r) => r.system === "C");

  return (
    <div className="tool wrap">
      <h1>Results for each speaker</h1>
      <EngineNotice />
      {problem && <p className="problem" role="alert">{problem}</p>}
      {data && !rows.length && <p className="empty">There are no results yet. They appear here after the experiments have run.</p>}
      {!!rows.length && (
        <>
          <p className="intro">
            Word error rate is the share of words a system gets wrong, so shorter is better. It can pass 100% when a system adds
            words. The thin line shows the 95% range: the true value could reasonably be anywhere along it.
          </p>
          {data!.practice && <p className="stamp">Practice numbers. Not a result.</p>}
          <div className="speakers">
            {speakers.map((name) => {
              const change = data!.differences.find((d) => d.comparison === "C - A" && d.speaker === name);
              return (
                <section key={name} aria-label={name}>
                  <h2>{/^[FM]\d/.test(name) ? `Speaker ${name}` : name[0]!.toUpperCase() + name.slice(1)}</h2>
                  {change && <p className="hint">Did personalisation help? <strong>{VERDICT[change.wer_verdict!] ?? change.wer_verdict}</strong></p>}
                  <table className="bars">
                    <thead className="sr"><tr><th scope="col">System</th><th scope="col">Word error rate</th><th scope="col">95% range</th></tr></thead>
                    <tbody>
                      {rows.filter((r) => r.speaker === name).map((r) => (
                        <tr key={r.system}>
                          <th scope="row">{SYSTEM_LABEL[r.system as SystemName]}</th>
                          <td className="value">{pct(r.wer)}</td>
                          <td className="range">
                            <span className="sr">{pct(r.wer_low)} to {pct(r.wer_high)}</span>
                            <span className="track" aria-hidden="true">
                              <span className={`bar ${r.system}`} style={{ width: `${(Number(r.wer) / top) * 100}%` }} />
                              <span className="line" style={{ left: `${(Number(r.wer_low) / top) * 100}%`, width: `${((Number(r.wer_high) - Number(r.wer_low)) / top) * 100}%` }} />
                            </span>
                          </td>
                        </tr>
                      ))}
                    </tbody>
                  </table>
                </section>
              );
            })}
          </div>
        </>
      )}
      {!!amounts.length && (
        <section className="amounts">
          <h2>How much speech is enough?</h2>
          <p className="intro">Word error rate of the personalised system (C) after learning from more of each person’s speech.</p>
          <table className="stack">
            <thead><tr><th scope="col">Speaker</th><th scope="col">Minutes of speech</th><th scope="col">Word error rate</th><th scope="col">95% range</th><th scope="col">Compared with general</th></tr></thead>
            <tbody>{amounts.map((r) => (
              <tr key={`${r.speaker}-${r.amount}`}>
                <th scope="row">{r.speaker}</th>
                <td data-label="Minutes">{r.amount === "all" ? `All (${Number(r.minutes).toFixed(1)})` : r.amount}</td>
                <td data-label="Word error rate">{pct(r.wer)}</td>
                <td data-label="95% range">{pct(r.wer_low)} to {pct(r.wer_high)}</td>
                <td data-label="Compared with general">{r.amount === "0" ? "This is the general system" : VERDICT[r.compared_with_general!] ?? r.compared_with_general}</td>
              </tr>
            ))}</tbody>
          </table>
        </section>
      )}
    </div>
  );
}
