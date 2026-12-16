import type { ComponentProps, ReactNode } from "react";

const cx = (...c: (string | false | null | undefined)[]) => c.filter(Boolean).join(" ");

export function Card({ title, action, children, className }: {
  title?: ReactNode; action?: ReactNode; children: ReactNode; className?: string;
}) {
  return (
    <section className={cx("rounded-xl border border-stone-200 bg-white shadow-sm", className)}>
      {(title || action) && (
        <div className="flex items-center justify-between border-b border-stone-100 px-5 py-3">
          <h2 className="font-semibold text-stone-800">{title}</h2>
          {action}
        </div>
      )}
      <div className="p-5">{children}</div>
    </section>
  );
}

export function Button({ variant = "primary", className, ...props }: ComponentProps<"button"> & {
  variant?: "primary" | "secondary" | "danger";
}) {
  const styles = {
    primary: "bg-brand-600 text-white hover:bg-brand-700",
    secondary: "border border-stone-300 bg-white text-stone-800 hover:bg-stone-50",
    danger: "bg-red-600 text-white hover:bg-red-700",
  }[variant];
  return (
    <button
      className={cx("rounded-lg px-4 py-2 text-sm font-medium transition disabled:opacity-50", styles, className)}
      {...props}
    />
  );
}

export function Input({ label, className, ...props }: ComponentProps<"input"> & { label: string }) {
  return (
    <label className="block text-sm">
      <span className="mb-1 block font-medium text-stone-700">{label}</span>
      <input
        className={cx("w-full rounded-lg border border-stone-300 px-3 py-2 focus:border-brand-600", className)}
        {...props}
      />
    </label>
  );
}

export function Select({ label, children, ...props }: ComponentProps<"select"> & { label: string }) {
  return (
    <label className="block text-sm">
      <span className="mb-1 block font-medium text-stone-700">{label}</span>
      <select className="w-full rounded-lg border border-stone-300 bg-white px-3 py-2" {...props}>
        {children}
      </select>
    </label>
  );
}

export function Badge({ tone = "neutral", children }: {
  tone?: "neutral" | "good" | "warn" | "bad" | "info"; children: ReactNode;
}) {
  const styles = {
    neutral: "bg-stone-100 text-stone-700",
    good: "bg-brand-100 text-brand-900",
    warn: "bg-amber-100 text-amber-900",
    bad: "bg-red-100 text-red-800",
    info: "bg-sky-100 text-sky-900",
  }[tone];
  return <span className={cx("inline-flex rounded-full px-2 py-0.5 text-xs font-medium", styles)}>{children}</span>;
}

export function Stat({ label, value, hint }: { label: string; value: ReactNode; hint?: string }) {
  return (
    <div className="rounded-xl border border-stone-200 bg-white p-4">
      <div className="text-xs uppercase tracking-wide text-stone-500">{label}</div>
      <div className="mt-1 text-2xl font-semibold text-stone-900">{value}</div>
      {hint && <div className="mt-1 text-xs text-stone-500">{hint}</div>}
    </div>
  );
}

export function Empty({ children }: { children: ReactNode }) {
  return <p className="py-6 text-center text-sm text-stone-500">{children}</p>;
}

export function Th({ children, className }: { children?: ReactNode; className?: string }) {
  return <th className={cx("px-3 py-2 text-left text-xs font-semibold uppercase text-stone-500", className)}>{children}</th>;
}

export function Td({ children, className }: { children?: ReactNode; className?: string }) {
  return <td className={cx("px-3 py-2 align-top", className)}>{children}</td>;
}

export const consentLabel = {
  app_only: { text: "App only", tone: "neutral" },
  app_and_training: { text: "App + training", tone: "good" },
  withdrawn: { text: "Withdrawn", tone: "bad" },
} as const;
