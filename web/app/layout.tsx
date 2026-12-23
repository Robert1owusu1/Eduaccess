import type { Metadata, Viewport } from "next";
import localFont from "next/font/local";
import Link from "next/link";
import { Nav } from "@/components/nav";
import { PROJECT_TITLE, SITE_NAME } from "@/lib/content";
import "./globals.css";

// Atkinson Hyperlegible was drawn to keep letters easy to tell apart.
const atkinson = localFont({ src: "./fonts/atkinson.woff2", weight: "200 800", variable: "--font", display: "swap" });

export const metadata: Metadata = {
  title: { default: `${SITE_NAME}: a speech recognition study in Ghana`, template: `%s | ${SITE_NAME}` },
  description:
    "A student research project testing whether speech recognition understands adults with cerebral palsy better when it learns one person’s voice.",
};
export const viewport: Viewport = { themeColor: "#1f2f8a" };

export default function RootLayout({ children }: { children: React.ReactNode }) {
  return (
    <html lang="en-GH" className={atkinson.variable}>
      <body>
        <a className="skip" href="#main">Skip to the main text</a>
        <header className="masthead">
          <div className="wrap">
            <Link href="/" className="name">{SITE_NAME}</Link>
            <Nav />
          </div>
        </header>
        <main id="main" tabIndex={-1}>{children}</main>
        <footer className="foot">
          <div className="wrap">
            <p className="foot-title">{PROJECT_TITLE}</p>
            <p>Research project PT11, BTech Computer Technology, 2026/2027.</p>
            <p>This website does not ask for your name, your voice or any other details.</p>
          </div>
        </footer>
      </body>
    </html>
  );
}
