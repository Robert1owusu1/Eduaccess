"use client";
import Link from "next/link";
import { usePathname } from "next/navigation";
import { useEngine } from "@/components/engine";

const LINKS = [
  ["/results", "Results"],
  ["/research", "Research"],
  ["/taking-part", "Taking part"],
  ["/try", "Try it"],
] as const;

/** Recordings are private, so their page is only offered on the computer that holds them. */
export function Nav() {
  const path = usePathname();
  const { local } = useEngine();
  const links = local ? [...LINKS, ["/recordings", "Recordings"] as const] : LINKS;
  return (
    <nav aria-label="Main">
      <ul>
        {links.map(([href, label]) => (
          <li key={href}>
            <Link href={href} aria-current={path === href ? "page" : undefined}>{label}</Link>
          </li>
        ))}
      </ul>
    </nav>
  );
}
