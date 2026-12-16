"use server";

import { revalidatePath } from "next/cache";
import { z } from "zod";
import { requireTeacher } from "@/lib/supabase/server";

// Both actions go through the teacher's RLS-bound client; the database only
// lets teachers touch review columns and consent on their own learners.

export async function reviewAttempt(learnerId: string, form: FormData) {
  const { supabase } = await requireTeacher();
  const attemptId = z.string().uuid().parse(form.get("attempt_id"));
  const corrected = String(form.get("corrected_transcript") ?? "").trim().slice(0, 300);
  const { error } = await supabase
    .from("attempts")
    .update({ corrected_transcript: corrected || null, flagged: form.get("flagged") === "on" })
    .eq("id", attemptId)
    .eq("learner_id", learnerId);
  if (error) throw new Error(`Could not save review: ${error.message}`);
  revalidatePath(`/learners/${learnerId}`);
}

export async function updateConsent(learnerId: string, form: FormData) {
  const { supabase } = await requireTeacher();
  const level = z.enum(["app_only", "app_and_training", "withdrawn"]).parse(form.get("consent"));
  const { error } = await supabase.from("learners").update({ consent_level: level }).eq("id", learnerId);
  if (error) throw new Error(`Could not update consent: ${error.message}`);
  revalidatePath(`/learners/${learnerId}`);
}
