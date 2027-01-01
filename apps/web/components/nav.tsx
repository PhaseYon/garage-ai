"use client";

import Link from "next/link";
import { usePathname } from "next/navigation";
import { useApi, usePolling } from "@/lib/cache";
import { isResearching } from "@/lib/items";
import { useMe } from "@/lib/me";
import { ITEMS } from "@/lib/moves";
import type { Item } from "@/lib/types";
import { GarageMenu } from "./garage-menu";
import { Icon } from "./icon";

const PRICING_MS = 5_000;
const QUIET_MS = 30_000;

const LINKS = [
  { href: "/boxes", title: "Home", icon: "home" },
  { href: "/exports", title: "Exports", icon: "exports" },
  { href: "/scan", title: "Scan", icon: "scan" },
  { href: "/money", title: "Money", icon: "money" },
  { href: "/settings", title: "Settings", icon: "gear" },
] as const;

const SCAN = "/scan";

export function Nav() {
  const pathname = usePathname();
  const { me, canEdit } = useMe();
  const { data: items } = useApi<Item[]>(ITEMS);
  usePolling(ITEMS, items?.some(isResearching) ? PRICING_MS : QUIET_MS);

  const toShip = items?.filter(({ status, archived_at }) => status === "sold" && !archived_at).length;
  const isCurrent = (href: string) =>
    pathname === href || (href === "/boxes" && pathname.startsWith("/box")) ? "page" : undefined;

  return (
    <header className="md:flex md:h-24 md:items-center md:gap-12">
      <div className="max-w-60 max-md:hidden">
        <GarageMenu />
      </div>
      <nav
        aria-label="Pages"
        className="fixed inset-x-0 bottom-0 z-20 flex border-t border-fill bg-white px-2 pb-[env(safe-area-inset-bottom)] md:static md:flex-1 md:items-center md:gap-8 md:border-0 md:p-0"
      >
        {LINKS.filter(({ href }) => href !== SCAN || canEdit || !me).map(({ href, title, icon }) => (
          <Link
            key={href}
            href={href}
            aria-current={isCurrent(href)}
            className={`relative grid min-w-0 flex-1 place-content-center justify-items-center text-sm/5 aria-[current]:font-semibold md:flex md:h-12 md:flex-none md:items-center md:gap-2 md:text-base ${href === SCAN ? "my-1 h-14 rounded-2xl bg-accent font-medium text-white hover:bg-accent/90 md:order-last md:my-0 md:ml-auto md:rounded-full md:px-6" : "h-16 text-soft aria-[current]:text-accent md:text-ink md:hover:text-accent"}`}
          >
            <Icon name={icon} className="size-6 md:hidden" />
            {title}
            {href === "/boxes" && !!toShip && (
              <span className="min-w-5 rounded-full bg-accent px-1.5 text-center text-xs/5 font-medium text-white tabular-nums max-md:absolute max-md:top-1.5 max-md:left-[calc(50%+0.25rem)] max-md:outline-2 max-md:outline-white">
                {toShip}
                <span className="sr-only"> to ship</span>
              </span>
            )}
          </Link>
        ))}
      </nav>
    </header>
  );
}
