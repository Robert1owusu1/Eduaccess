import Link from "next/link";
import { notFound } from "next/navigation";
import { Badge, Card, consentLabel, Empty, Td, Th } from "@/components/ui";
import { requireTeacher } from "@/lib/supabase/server";
import { pct } from "@/lib/learner-accounts";
import type { LearnerProgress, TopicRow } from "@/lib/types";
import { addLearner, setAssignment } from "./actions";
import { AddLearnerForm } from "./add-learner-form";

export default async function ClassPage({ params }: { params: Promise<{ id: string }> }) {
  const { id } = await params;
  const { supabase } = await requireTeacher();
  const { data: klass } = await supabase.from("classes").select("id,name,level,subject").eq("id", id).maybeSingle();
  if (!klass) notFound();

  const [{ data: learners }, { data: topics }, { data: assigned }] = await Promise.all([
    supabase.from("learner_progress").select("*").eq("class_id", id).order("learner_code"),
    supabase.from("topics").select("id,name,level").eq("level", klass.level).order("name"),
    supabase.from("assignments").select("topic_id").eq("class_id", id),
  ]);
  const assignedIds = new Set((assigned ?? []).map((a) => a.topic_id as string));

  return (
    <div className="space-y-6">
      <div>
        <Link href="/" className="text-sm text-stone-500 hover:text-stone-800">← All classes</Link>
        <h1 className="mt-1 text-2xl font-semibold">{klass.name}</h1>
        <p className="text-sm text-stone-600">{klass.level} · {klass.subject}</p>
      </div>

      <div className="grid gap-6 lg:grid-cols-3">
        <Card title="Learners" className="lg:col-span-2">
          {!learners?.length ? (
            <Empty>No learners yet. Add one with the form.</Empty>
          ) : (
            <div className="overflow-x-auto">
              <table className="w-full text-sm">
                <thead className="border-b border-stone-200">
                  <tr>
                    <Th>Code</Th><Th>Consent</Th><Th>Answers</Th><Th>First-try</Th><Th>Correct</Th>
                    <Th>Tap fallback</Th><Th>Personal model</Th><Th />
                  </tr>
                </thead>
                <tbody className="divide-y divide-stone-100">
                  {(learners as LearnerProgress[]).map((l) => {
                    const c = consentLabel[l.consent_level];
                    return (
                      <tr key={l.learner_id}>
                        <Td className="font-mono font-medium">{l.learner_code}</Td>
                        <Td><Badge tone={c.tone}>{c.text}</Badge></Td>
                        <Td>{l.attempts}</Td>
                        <Td>{pct(l.first_try_rate)}</Td>
                        <Td>{pct(l.accuracy)}</Td>
                        <Td>{pct(l.tap_fallback_rate)}</Td>
                        <Td>
                          {l.adapter_version ? (
                            <span title="Word error rate: base model → personal model">
                              v{l.adapter_version} · WER {pct(l.wer_baseline)} → {pct(l.wer_current)}
                            </span>
                          ) : <span className="text-stone-400">Base model</span>}
                        </Td>
                        <Td>
                          <Link href={`/learners/${l.learner_id}`} className="text-brand-700 hover:underline">
                            Open{l.flagged > 0 && <Badge tone="warn">{l.flagged}</Badge>}
                          </Link>
                        </Td>
                      </tr>
                    );
                  })}
                </tbody>
              </table>
            </div>
          )}
        </Card>

        <div className="space-y-6">
          <Card title="Add a learner">
            <AddLearnerForm action={addLearner.bind(null, id)} />
          </Card>
          <Card title="Topics assigned">
            {!topics?.length ? <Empty>No topics for {klass.level} yet.</Empty> : (
              <ul className="space-y-2">
                {(topics as TopicRow[]).map((t) => {
                  const on = assignedIds.has(t.id);
                  return (
                    <li key={t.id}>
                      <form action={setAssignment.bind(null, id)} className="flex items-center justify-between gap-2">
                        <input type="hidden" name="topic_id" value={t.id} />
                        <input type="hidden" name="assigned" value={String(on)} />
                        <span className="text-sm">{t.name}</span>
                        <button className={`rounded-full px-3 py-1 text-xs font-medium ${on ? "bg-brand-600 text-white" : "border border-stone-300"}`}
                                aria-pressed={on}>
                          {on ? "Assigned" : "Assign"}
                        </button>
                      </form>
                    </li>
                  );
                })}
              </ul>
            )}
          </Card>
        </div>
      </div>
    </div>
  );
}
