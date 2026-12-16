"use server";

import { revalidatePath } from "next/cache";
import { z } from "zod";
import { createAdminClient } from "@/lib/supabase/admin";
import { requireTeacher } from "@/lib/supabase/server";
import { generatePin, isValidCode, learnerEmail, normalizeCode, suggestCode } from "@/lib/learner-accounts";

export type AddLearnerState =
  | { status: "idle" }
  | { status: "created"; code: string; pin: string }
  | { status: "error"; message: string };

const Consent = z.enum(["app_only", "app_and_training"]);

/** Proves with the teacher's own (RLS-bound) client that they own the class. */
async function ownedClass(classId: string) {
  const { supabase, user } = await requireTeacher();
  const { data } = await supabase.from("classes").select("id,level").eq("id", classId).maybeSingle();
  if (!data) throw new Error("Class not found");
  return { supabase, user, klass: data };
}

export async function addLearner(classId: string, _prev: AddLearnerState, form: FormData): Promise<AddLearnerState> {
  const { user, klass } = await ownedClass(classId);
  const consent = Consent.safeParse(form.get("consent"));
  if (!consent.success) return { status: "error", message: "Choose the consent level the guardian signed." };
  if (form.get("guardian_confirmed") !== "on") {
    return { status: "error", message: "Confirm that a signed guardian consent form is on file." };
  }
  const code = normalizeCode(String(form.get("code") || "")) || suggestCode(klass.level);
  if (!isValidCode(code)) return { status: "error", message: "Codes use 3–16 letters, numbers or dashes." };

  const admin = createAdminClient();
  const pin = generatePin();
  const { data: created, error: authErr } = await admin.auth.admin.createUser({
    email: learnerEmail(code),
    password: pin,
    email_confirm: true,
    app_metadata: { role: "learner", learner_code: code },
  });
  if (authErr || !created.user) {
    const taken = authErr?.message.toLowerCase().includes("already");
    return { status: "error", message: taken ? `Code ${code} is already used.` : "Could not create the account." };
  }

  const { error } = await admin.from("learners").insert({
    id: created.user.id,
    class_id: classId,
    learner_code: code,
    consent_level: consent.data,
    consent_recorded_at: new Date().toISOString(),
    consent_recorded_by: user.id,
  });
  if (error) {
    await admin.auth.admin.deleteUser(created.user.id); // compensate: no orphan accounts
    return { status: "error", message: "Could not add the learner. Please try again." };
  }
  revalidatePath(`/classes/${classId}`);
  return { status: "created", code, pin };
}

export async function resetPin(classId: string, learnerId: string): Promise<{ pin: string }> {
  const { supabase } = await ownedClass(classId);
  const { data } = await supabase.from("learners").select("id").eq("id", learnerId).eq("class_id", classId).maybeSingle();
  if (!data) throw new Error("Learner not found");
  const pin = generatePin();
  const { error } = await createAdminClient().auth.admin.updateUserById(learnerId, { password: pin });
  if (error) throw new Error("Could not reset PIN");
  return { pin };
}

export async function setAssignment(classId: string, form: FormData) {
  const { supabase } = await ownedClass(classId);
  const topicId = z.string().uuid().parse(form.get("topic_id"));
  if (form.get("assigned") === "true") {
    await supabase.from("assignments").delete().eq("class_id", classId).eq("topic_id", topicId);
  } else {
    await supabase.from("assignments").insert({ class_id: classId, topic_id: topicId });
  }
  revalidatePath(`/classes/${classId}`);
}
