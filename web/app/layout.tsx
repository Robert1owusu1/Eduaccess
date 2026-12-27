import type { Metadata, Viewport } from "next";
import localFont from "next/font/local";
import Link from "next/link";
import { EngineProvider } from "@/components/engine";
import { Nav } from "@/components/nav";
import { PROJECT_TITLE, SITE_NAME } from "@/lib/content";
import "./globals.css";

// Atkinson Hyperlegible was drawn to keep letters easy to tell apart.
const atkinson = localFont({ src: "./fonts/atkinson.woff2", weight: "200 800", variable: "--font", display: "swap" });

export const metadata: Metadata = {
  title: { default: `${SITE_NAME}: a speech recognition study in Ghana`, template: `%s | ${SITE_NAME}` },
  description:
    "The front-end of a student research project testing whether speech recognition understands adults with cerebral palsy better when it learns one person’s voice.",
};
export const viewport: Viewport = { themeColor: "#1f2f8a" };

export default function RootLayout({ children }: { children: React.ReactNode }) {
  return (
    <html lang="en-GH" className={atkinson.variable}>
      <body>
        <a className="skip" href="#main">Skip to the main text</a>
        <EngineProvider>
        <header className="masthead">
          <div className="wrap">
            <Link href="/" className="name">{SITE_NAME}</Link>
            <Nav />
          </div>
        </header>
        <main id="main" tabIndex={-1}>{children}</main>
        </EngineProvider>
        <footer className="foot">
          <div className="wrap">
            <p className="foot-title">{PROJECT_TITLE}</p>
            <p>Research project PT11, BTech Computer Technology, 2026/2027.</p>
            <p>Recordings stay on this computer. This page does not save them or send them anywhere.</p>
            <ul>
              <li><Link href="/">About the study</Link></li>
              <li><Link href="/results">Results</Link></li>
              <li><Link href="/research">Research</Link></li>
              <li><Link href="/taking-part">Taking part</Link></li>
              <li><Link href="/try">Try it</Link></li>
            </ul>
          </div>
        </footer>
      </body>
    </html>
  );
}
