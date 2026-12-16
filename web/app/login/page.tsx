import type { Metadata } from "next";
import { Card, Input } from "@/components/ui";
import { signIn, signUp } from "./actions";

export const metadata: Metadata = { title: "Sign in" };

const messages: Record<string, string> = {
  invalid: "Email or password is incorrect.",
  learner: "Learner accounts sign in on the EduAccess app, not here.",
  signup: "Check your email to confirm your account, then sign in.",
  weak: "Use at least 8 characters for your password.",
};

export default async function LoginPage({ searchParams }: { searchParams: Promise<{ error?: string; ok?: string }> }) {
  const { error, ok } = await searchParams;
  const note = messages[error ?? ok ?? ""];
  return (
    <div className="mx-auto mt-10 max-w-md">
      <h1 className="mb-2 text-2xl font-semibold">Teacher sign in</h1>
      <p className="mb-6 text-sm text-stone-600">
        Manage your classes, follow each learner&apos;s progress and review recordings the app was unsure about.
      </p>
      {note && (
        <p role="status" className={`mb-4 rounded-lg p-3 text-sm ${error ? "bg-red-50 text-red-800" : "bg-brand-50 text-brand-900"}`}>
          {note}
        </p>
      )}
      <Card>
        <form className="space-y-4">
          <Input label="Email" name="email" type="email" autoComplete="email" required />
          <Input label="Password" name="password" type="password" autoComplete="current-password" required minLength={8} />
          <Input label="Your name (new accounts only)" name="display_name" autoComplete="name" />
          <div className="flex gap-3">
            <button formAction={signIn} className="rounded-lg bg-brand-600 px-4 py-2 text-sm font-medium text-white hover:bg-brand-700">
              Sign in
            </button>
            <button formAction={signUp} className="rounded-lg border border-stone-300 px-4 py-2 text-sm font-medium hover:bg-stone-50">
              Create account
            </button>
          </div>
        </form>
      </Card>
    </div>
  );
}
