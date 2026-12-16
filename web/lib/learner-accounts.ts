// Pure helpers for learner accounts (unit-tested in learner-accounts.test.ts).
// Learners never get an email address: they sign in on the app with their
// learner code + a 6-digit PIN, mapped to a synthetic, undeliverable address.

export const LEARNER_EMAIL_DOMAIN = "learners.eduaccess.invalid";

const CODE_RE = /^[A-Z0-9-]{3,16}$/;
const SAFE_CHARS = "ABCDEFGHJKLMNPQRSTUVWXYZ23456789"; // no 0/O or 1/I confusion

export function normalizeCode(raw: string): string {
  return raw.trim().toUpperCase().replace(/\s+/g, "-");
}

export function isValidCode(code: string): boolean {
  return CODE_RE.test(code);
}

export function learnerEmail(code: string): string {
  if (!isValidCode(code)) throw new Error(`invalid learner code: ${code}`);
  return `${code.toLowerCase()}@${LEARNER_EMAIL_DOMAIN}`;
}

function randomInt(maxExclusive: number): number {
  const buf = new Uint32Array(1);
  // Rejection sampling avoids modulo bias.
  const limit = Math.floor(0x1_0000_0000 / maxExclusive) * maxExclusive;
  do crypto.getRandomValues(buf);
  while (buf[0]! >= limit);
  return buf[0]! % maxExclusive;
}

export function generatePin(): string {
  let pin = "";
  for (let i = 0; i < 6; i++) pin += String(randomInt(10));
  // Avoid trivially guessable PINs.
  if (/^(\d)\1{5}$/.test(pin) || "0123456789".includes(pin) || "9876543210".includes(pin)) return generatePin();
  return pin;
}

export function suggestCode(level: string): string {
  let suffix = "";
  for (let i = 0; i < 4; i++) suffix += SAFE_CHARS[randomInt(SAFE_CHARS.length)];
  return `${level.toUpperCase()}-${suffix}`;
}

export function pct(v: number | null | undefined): string {
  return v == null ? "—" : `${Math.round(v * 100)}%`;
}
