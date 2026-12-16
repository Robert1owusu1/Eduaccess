"use client";

import { useFormStatus } from "react-dom";
import { Button } from "./ui";

export function SubmitButton({ children, pendingText = "Saving…", variant }: {
  children: React.ReactNode; pendingText?: string; variant?: "primary" | "secondary" | "danger";
}) {
  const { pending } = useFormStatus();
  return (
    <Button type="submit" disabled={pending} variant={variant} aria-busy={pending}>
      {pending ? pendingText : children}
    </Button>
  );
}
