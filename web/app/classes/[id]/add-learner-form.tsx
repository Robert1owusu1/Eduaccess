"use client";

import { useActionState, useState } from "react";
import { Input, Select } from "@/components/ui";
import { SubmitButton } from "@/components/submit-button";
import type { AddLearnerState } from "./actions";

export function AddLearnerForm({ action }: {
  action: (prev: AddLearnerState, form: FormData) => Promise<AddLearnerState>;
}) {
  const [state, formAction] = useActionState(action, { status: "idle" } as AddLearnerState);
  const [shown, setShown] = useState(true);

  return (
    <div className="space-y-4">
      {state.status === "created" && shown && (
        <div role="alert" className="rounded-lg border border-brand-600 bg-brand-50 p-4 text-sm">
          <p className="font-semibold text-brand-900">Learner added. Write these down now — the PIN is shown only once.</p>
          <dl className="mt-2 grid grid-cols-2 gap-2 font-mono text-lg">
            <dt className="text-stone-600">Code</dt><dd>{state.code}</dd>
            <dt className="text-stone-600">PIN</dt><dd>{state.pin}</dd>
          </dl>
          <button onClick={() => setShown(false)} className="mt-2 text-xs underline">I have written it down</button>
        </div>
      )}
      {state.status === "error" && <p role="alert" className="rounded-lg bg-red-50 p-3 text-sm text-red-800">{state.message}</p>}

      <form action={(fd) => { setShown(true); return formAction(fd); }} className="space-y-4">
        <Input label="Learner code (leave blank to generate)" name="code" placeholder="B5-K7QM" maxLength={16}
               autoComplete="off" />
        <p className="-mt-2 text-xs text-stone-500">Use a code, never the child&apos;s name.</p>
        <Select label="Guardian consent" name="consent" defaultValue="app_only">
          <option value="app_only">Use the app only (no recordings kept)</option>
          <option value="app_and_training">App + keep recordings to improve their model</option>
        </Select>
        <label className="flex items-start gap-2 text-sm">
          <input type="checkbox" name="guardian_confirmed" className="mt-1" required />
          <span>A signed guardian consent form for this level is on file, and the learner agreed in simple words.</span>
        </label>
        <SubmitButton pendingText="Adding…">Add learner</SubmitButton>
      </form>
    </div>
  );
}
