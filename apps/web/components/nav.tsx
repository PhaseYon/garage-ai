"use client";

import Link from "next/link";
import { usePathname, useRouter } from "next/navigation";
import { Icon } from "./icon";

const LINKS = [
  { href: "/", title: "Home", icon: "home" },
  { href: "/scan", title: "Scan", icon: "scan" },
  { href: "/items", title: "Items" },
  { href: "/exports", title: "Exports", icon: "exports" },
] as const;

const TITLES: Record<string, string> = {
  "/items": "Items",
  "/exports": "Exports",
  "/settings": "Settings",
};

const isStep = (pathname: string) => /^\/(scan|items\/)/.test(pathname);

export function Nav() {
  const pathname = usePathname();
  const isCurrent = (href: string) =>
    pathname === href || (href !== "/" && pathname.startsWith(href)) ? "page" : undefined;

  return (
    <nav className="md:flex md:h-24 md:items-center">
      <div className="fixed inset-x-0 bottom-0 z-10 flex border-t border-fill bg-white px-6 pb-[env(safe-area-inset-bottom)] md:static md:gap-10 md:border-0 md:p-0">
        {LINKS.map(({ href, title, ...link }) => (
          <Link
            key={href}
            href={href}
            aria-current={isCurrent(href)}
            className={`grid h-16 flex-1 place-content-center justify-items-center text-soft aria-[current]:font-semibold aria-[current]:text-accent md:min-w-12 md:flex-none md:justify-items-start md:text-ink md:aria-[current]:text-ink ${"icon" in link ? "" : "max-md:hidden"}`}
          >
            {"icon" in link && (
              <span className="md:hidden">
                <Icon name={link.icon} />
              </span>
            )}
            {title}
          </Link>
        ))}
      </div>
      <Link
        href="/settings"
        aria-label="Settings"
        aria-current={isCurrent("/settings")}
        className={`absolute top-2 right-5 grid size-12 place-items-center md:static md:mr-18 md:ml-auto ${isStep(pathname) ? "max-md:hidden" : ""}`}
      >
        <Icon name="gear" />
      </Link>
    </nav>
  );
}

export function Heading() {
  const pathname = usePathname();
  const router = useRouter();

  if (pathname === "/scan") return null;
  if (isStep(pathname)) {
    return (
      <Link
        href="/items"
        className="mt-2 ml-7 flex h-12 w-fit items-center gap-2 pr-3 md:ml-0"
        onClick={(event) => {
          if (window.history.length < 2) return;
          event.preventDefault();
          router.back();
        }}
      >
        <Icon name="back" />
        Back
      </Link>
    );
  }
  return (
    <h1 className="flex h-16 items-center px-8 md:sr-only">
      <span className={pathname === "/" ? "sr-only" : ""}>
        {pathname === "/" ? "Home" : (TITLES[pathname] ?? "Page not found")}
      </span>
    </h1>
  );
}
