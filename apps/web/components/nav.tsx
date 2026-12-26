"use client";

import Link from "next/link";
import { usePathname } from "next/navigation";
import { Icon } from "./icon";

const LINKS = [
  ["/", "Scan", "scan"],
  ["/items", "Items", "box"],
  ["/exports", "Exports", "download"],
  ["/settings", "Settings", "settings"],
] as const;

export function Nav() {
  const pathname = usePathname();
  return (
    <nav className="fixed inset-x-0 bottom-0 z-10 border-t border-line bg-card pb-[env(safe-area-inset-bottom)] sm:sticky sm:top-0 sm:bottom-auto sm:border-t-0 sm:border-b sm:pb-0">
      <div className="mx-auto flex max-w-3xl sm:px-2">
        {LINKS.map(([href, label, icon]) => {
          const isCurrent = href === "/" ? pathname === "/" : pathname.startsWith(href);
          return (
            <Link
              key={href}
              href={href}
              aria-current={isCurrent ? "page" : undefined}
              className="flex min-h-16 flex-1 flex-col items-center justify-center gap-0.5 text-xs font-medium text-muted aria-[current]:text-accent sm:min-h-14 sm:flex-none sm:flex-row sm:gap-2 sm:px-3 sm:text-base"
            >
              <Icon name={icon} />
              {label}
            </Link>
          );
        })}
      </div>
    </nav>
  );
}
