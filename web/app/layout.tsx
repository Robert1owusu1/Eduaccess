import type { Metadata } from "next";
import Link from "next/link";
import "./globals.css";

export const metadata: Metadata = {
  title: { default: "EduAccess", template: "%s · EduAccess" },
  description: "Teacher dashboard for EduAccess, the voice-first learning app for learners with speech and writing difficulties.",
};

export default function RootLayout({ children }: { children: React.ReactNode }) {
  return (
    <html lang="en-GH">
      <body className="min-h-screen">
        <header className="border-b border-stone-200 bg-white">
          <div className="mx-auto flex max-w-6xl items-center justify-between px-6 py-4">
            <Link href="/" className="flex items-center gap-2 font-semibold text-brand-900">
              <span aria-hidden className="grid size-8 place-items-center rounded-lg bg-brand-600 text-white">E</span>
              EduAccess <span className="font-normal text-stone-500">Teacher</span>
            </Link>
            <form action="/login/signout" method="post">
              <button className="text-sm text-stone-600 hover:text-stone-900">Sign out</button>
            </form>
          </div>
        </header>
        <main className="mx-auto max-w-6xl px-6 py-8">{children}</main>
      </body>
    </html>
  );
}
