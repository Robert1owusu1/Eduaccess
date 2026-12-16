import Link from "next/link";
import { Card, Empty, Input, Select, Stat } from "@/components/ui";
import { SubmitButton } from "@/components/submit-button";
import { requireTeacher } from "@/lib/supabase/server";
import { pct } from "@/lib/learner-accounts";
import type { ClassRow, LearnerProgress } from "@/lib/types";
import { createClass } from "./actions";

export default async function Home() {
  const { supabase, user } = await requireTeacher();
  const [{ data: classes }, { data: progress }] = await Promise.all([
    supabase.from("classes").select("id,name,level,subject,created_at").order("created_at"),
    supabase.from("learner_progress").select("*"),
  ]);
  const rows = (progress ?? []) as LearnerProgress[];
  const byClass = (id: string) => rows.filter((r) => r.class_id === id);
  const voiceLearners = rows.filter((r) => r.voice_attempts > 0);
  const avgFirstTry = voiceLearners.length
    ? voiceLearners.reduce((s, r) => s + (r.first_try_rate ?? 0), 0) / voiceLearners.length
    : null;

  return (
    <div className="space-y-8">
      <div>
        <h1 className="text-2xl font-semibold">Welcome back</h1>
        <p className="text-sm text-stone-600">Signed in as {user.email}</p>
      </div>

      <div className="grid gap-4 sm:grid-cols-4">
        <Stat label="Classes" value={classes?.length ?? 0} />
        <Stat label="Learners" value={rows.length} />
        <Stat label="Answers recorded" value={rows.reduce((s, r) => s + r.attempts, 0)} />
        <Stat label="First-try recognition" value={pct(avgFirstTry)} hint="Average over learners using voice" />
      </div>

      <div className="grid gap-6 lg:grid-cols-3">
        <Card title="Your classes" className="lg:col-span-2">
          {!classes?.length ? (
            <Empty>No classes yet. Create your first class to add learners.</Empty>
          ) : (
            <ul className="divide-y divide-stone-100">
              {(classes as ClassRow[]).map((c) => {
                const ls = byClass(c.id);
                const flagged = ls.reduce((s, r) => s + r.flagged, 0);
                return (
                  <li key={c.id}>
                    <Link href={`/classes/${c.id}`} className="flex items-center justify-between py-3 hover:text-brand-700">
                      <span>
                        <span className="font-medium">{c.name}</span>
                        <span className="ml-2 text-sm text-stone-500">{c.level} · {c.subject}</span>
                      </span>
                      <span className="text-sm text-stone-600">
                        {ls.length} learner{ls.length === 1 ? "" : "s"}
                        {flagged > 0 && <span className="ml-3 text-amber-700">{flagged} to review</span>}
                      </span>
                    </Link>
                  </li>
                );
              })}
            </ul>
          )}
        </Card>

        <Card title="New class">
          <form action={createClass} className="space-y-4">
            <Input label="Class name" name="name" placeholder="Basic 5 Gold" required maxLength={80} />
            <Select label="Level" name="level" defaultValue="B5">
              {["B4", "B5", "B6", "JHS1", "JHS2", "JHS3"].map((l) => <option key={l}>{l}</option>)}
            </Select>
            <SubmitButton>Create class</SubmitButton>
          </form>
        </Card>
      </div>
    </div>
  );
}
