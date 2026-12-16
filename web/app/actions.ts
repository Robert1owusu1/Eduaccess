"use server";

import { revalidatePath } from "next/cache";
import { redirect } from "next/navigation";
import { z } from "zod";
import { requireTeacher } from "@/lib/supabase/server";

const ClassInput = z.object({
  name: z.string().trim().min(1).max(80),
  level: z.enum(["B4", "B5", "B6", "JHS1", "JHS2", "JHS3"]),
});

export async function createClass(form: FormData) {
  const { supabase, user } = await requireTeacher();
  const input = ClassInput.parse({ name: form.get("name"), level: form.get("level") });
  const { data, error } = await supabase
    .from("classes")
    .insert({ ...input, teacher_id: user.id })
    .select("id")
    .single();
  if (error) throw new Error(`Could not create class: ${error.message}`);
  revalidatePath("/");
  redirect(`/classes/${data.id}`);
}
