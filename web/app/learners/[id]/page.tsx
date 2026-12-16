import Link from "next/link";
import { notFound } from "next/navigation";
import { Badge, Button, Card, consentLabel, Empty, Select, Stat, Td, Th } from "@/components/ui";
import { WerChart } from "@/components/wer-chart";
import { requireTeacher } from "@/lib/supabase/server";
import { pct } from "@/lib/learner-accounts";
import type { AdapterRow, AttemptRow, LearnerProgress } from "@/lib/types";
import { reviewAttempt, updateConsent } from "./actions";

const statusTone = { active: "good", candidate: "info", rejected: "bad", retired: "neutral" } as const;

export default async function LearnerPage({ params, searchParams }: {
  params: Promise<{ id: string }>; searchParams: Promise<{ filter?: string }>;
}) {
  const { id } = await params;
  const { filter } = await searchParams;
  const { supabase } = await requireTeacher();

  const { data: progress } = await supabase.from("learner_progress").select("*").eq("learner_id", id).maybeSingle();
  if (!progress) notFound();
  const p = progress as LearnerProgress;

  let attemptsQuery = supabase
    .from("attempts")
    .select("id,question_id,input_method,recognition_tries,raw_transcript,confirmed_text,matched_option,asr_confidence,is_correct,audio_path,flagged,corrected_transcript,created_at,questions(prompt)")
    .eq("learner_id", id)
    .order("created_at", { ascending: false })
    .limit(50);
  if (filter === "flagged") attemptsQuery = attemptsQuery.eq("flagged", true);
  if (filter === "unsure") attemptsQuery = attemptsQuery.lt("asr_confidence", 0.55);

  const [{ data: attempts }, { data: adapters }] = await Promise.all([
    attemptsQuery,
    supabase.from("adapters").select("*").eq("learner_id", id).order("version"),
  ]);
  const rows = (attempts ?? []) as unknown as AttemptRow[];

  // Short-lived signed URLs: recordings are never public.
  const paths = rows.map((a) => a.audio_path).filter((x): x is string => !!x);
  const signed = paths.length
    ? (await supabase.storage.from("recordings").createSignedUrls(paths, 600)).data ?? []
    : [];
  const urlFor = new Map(signed.map((s) => [s.path, s.signedUrl] as const));

  const history = (adapters ?? []) as AdapterRow[];
  const chart = history
    .filter((a) => a.status !== "candidate")
    .map((a) => ({ version: `v${a.version}${a.status === "rejected" ? " ✕" : ""}`, base: a.wer_baseline, personal: a.wer_candidate }));
  const c = consentLabel[p.consent_level];

  return (
    <div className="space-y-6">
      <div>
        <Link href={`/classes/${p.class_id}`} className="text-sm text-stone-500 hover:text-stone-800">← Class</Link>
        <h1 className="mt-1 flex items-center gap-3 text-2xl font-semibold">
          <span className="font-mono">{p.learner_code}</span> <Badge tone={c.tone}>{c.text}</Badge>
        </h1>
      </div>

      <div className="grid gap-4 sm:grid-cols-4">
        <Stat label="Answers" value={p.attempts} hint={`${p.voice_attempts} by voice`} />
        <Stat label="First-try recognition" value={pct(p.first_try_rate)} hint="Voice answers confirmed on the first try" />
        <Stat label="Correct" value={pct(p.accuracy)} />
        <Stat label="Personal model" value={p.adapter_version ? `v${p.adapter_version}` : "Base"}
              hint={p.adapter_version ? `WER ${pct(p.wer_baseline)} → ${pct(p.wer_current)}` : "Needs consented recordings"} />
      </div>

      <div className="grid gap-6 lg:grid-cols-3">
        <Card title="How well the app understands this learner" className="lg:col-span-2">
          {chart.length ? <WerChart data={chart} /> : (
            <Empty>No personal model yet. One is trained automatically once enough confirmed recordings exist.</Empty>
          )}
          {history.length > 0 && (
            <table className="mt-4 w-full text-sm">
              <thead><tr><Th>Version</Th><Th>Status</Th><Th>Clips (train / test)</Th><Th>Decision</Th></tr></thead>
              <tbody className="divide-y divide-stone-100">
                {history.map((a) => (
                  <tr key={a.id}>
                    <Td>v{a.version}</Td>
                    <Td><Badge tone={statusTone[a.status]}>{a.status}</Badge></Td>
                    <Td>{a.train_clips} / {a.eval_clips}</Td>
                    <Td className="text-stone-600">{a.decision_reason ?? "—"}</Td>
                  </tr>
                ))}
              </tbody>
            </table>
          )}
        </Card>

        <Card title="Guardian consent">
          <form action={updateConsent.bind(null, id)} className="space-y-3">
            <Select label="Consent level" name="consent" defaultValue={p.consent_level}>
              <option value="app_only">App only</option>
              <option value="app_and_training">App + training</option>
              <option value="withdrawn">Withdrawn</option>
            </Select>
            <p className="text-xs text-stone-500">
              Changing away from “App + training” immediately detaches all recordings from training.
            </p>
            <Button type="submit" variant="secondary">Update consent</Button>
          </form>
        </Card>
      </div>

      <Card
        title="Recent answers"
        action={
          <nav className="flex gap-3 text-sm">
            {[["", "All"], ["unsure", "Model unsure"], ["flagged", "Flagged"]].map(([f, label]) => (
              <Link key={f} href={f ? `?filter=${f}` : "?"}
                    className={(filter ?? "") === f ? "font-semibold text-brand-700" : "text-stone-500"}>{label}</Link>
            ))}
          </nav>
        }
      >
        {!rows.length ? <Empty>No answers here yet.</Empty> : (
          <ul className="divide-y divide-stone-100">
            {rows.map((a) => (
              <li key={a.id} className="grid gap-3 py-4 md:grid-cols-[1fr_auto]">
                <div className="space-y-1 text-sm">
                  <p className="font-medium">{a.questions?.prompt ?? "Question"}</p>
                  <p>
                    <Badge tone={a.is_correct ? "good" : "bad"}>{a.is_correct ? "Correct" : "Not yet"}</Badge>{" "}
                    <Badge>{a.input_method === "voice" ? `Voice · ${a.recognition_tries} tr${a.recognition_tries === 1 ? "y" : "ies"}` : "Tapped"}</Badge>{" "}
                    {a.asr_confidence != null && <Badge tone={a.asr_confidence < 0.55 ? "warn" : "neutral"}>model {pct(a.asr_confidence)} sure</Badge>}
                  </p>
                  {a.raw_transcript && <p className="text-stone-600">Heard: “{a.raw_transcript}”</p>}
                  <p className="text-stone-600">Confirmed: “{a.confirmed_text}”{a.matched_option && ` (option ${a.matched_option})`}</p>
                  {a.audio_path && urlFor.get(a.audio_path) && (
                    <audio controls preload="none" src={urlFor.get(a.audio_path) ?? undefined} className="mt-1 h-8" />
                  )}
                </div>
                {a.input_method === "voice" && (
                  <form action={reviewAttempt.bind(null, id)} className="flex flex-col gap-2 md:w-72">
                    <input type="hidden" name="attempt_id" value={a.id} />
                    <label className="text-xs font-medium text-stone-600">
                      What the learner actually said
                      <input name="corrected_transcript" defaultValue={a.corrected_transcript ?? ""}
                             className="mt-1 w-full rounded-lg border border-stone-300 px-2 py-1 text-sm" />
                    </label>
                    <label className="flex items-center gap-2 text-xs">
                      <input type="checkbox" name="flagged" defaultChecked={a.flagged} /> Flag for review
                    </label>
                    <Button type="submit" variant="secondary">Save</Button>
                  </form>
                )}
              </li>
            ))}
          </ul>
        )}
      </Card>
    </div>
  );
}
