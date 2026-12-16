"use server";

import { redirect } from "next/navigation";
import { createClient } from "@/lib/supabase/server";

export async function signIn(form: FormData) {
  const supabase = await createClient();
  const { data, error } = await supabase.auth.signInWithPassword({
    email: String(form.get("email") ?? "").trim(),
    password: String(form.get("password") ?? ""),
  });
  if (error) redirect("/login?error=invalid");
  if (data.user?.app_metadata?.role === "learner") {
    await supabase.auth.signOut();
    redirect("/login?error=learner");
  }
  redirect("/");
}

export async function signUp(form: FormData) {
  const password = String(form.get("password") ?? "");
  if (password.length < 8) redirect("/login?error=weak");
  const supabase = await createClient();
  const { error } = await supabase.auth.signUp({
    email: String(form.get("email") ?? "").trim(),
    password,
    options: { data: { display_name: String(form.get("display_name") ?? "").trim() || undefined } },
  });
  if (error) redirect("/login?error=invalid");
  redirect("/login?ok=signup");
}
