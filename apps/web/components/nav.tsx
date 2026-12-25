"use client";

import Link from "next/link";
import { usePathname } from "next/navigation";

const LINKS = [
  ["/", "Scan"],
  ["/items", "Items"],
  ["/exports", "Exports"],
  ["/settings", "Settings"],
] as const;

export function Nav() {
  const pathname = usePathname();
  return (
    <nav className="sticky top-0 z-10 border-b border-line bg-card">
      <div className="mx-auto flex max-w-3xl px-2">
        {LINKS.map(([href, label]) => {
          const isCurrent = href === "/" ? pathname === "/" : pathname.startsWith(href);
          return (
            <Link
              key={href}
              href={href}
              aria-current={isCurrent ? "page" : undefined}
              className="flex min-h-12 items-center border-b-2 border-transparent px-3 text-muted aria-[current]:border-accent aria-[current]:font-semibold aria-[current]:text-ink"
            >
              {label}
            </Link>
          );
        })}
      </div>
    </nav>
  );
}
