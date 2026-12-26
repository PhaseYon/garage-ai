"use client";

import Link from "next/link";
import { usePathname, useRouter } from "next/navigation";
import { Icon } from "./icon";

const TITLES = { "/": "Home", "/scan": "Scan", "/items": "Items", "/exports": "Exports" };

const backClass = "mt-2 ml-7 flex h-12 w-fit items-center gap-2 pr-3 md:ml-0";

const isStep = (pathname: string) => /^\/(scan|items\/)/.test(pathname);

export function Nav() {
  const pathname = usePathname();
  const isCurrent = (href: string) =>
    pathname === href || (href !== "/" && pathname.startsWith(href)) ? "page" : undefined;

  return (
    <nav className={`md:flex md:h-24 md:items-center ${isStep(pathname) ? "max-md:hidden" : ""}`}>
      <div className="fixed inset-x-0 bottom-0 z-10 flex px-6 pb-[calc(0.5rem+env(safe-area-inset-bottom))] md:static md:gap-10 md:p-0">
        {Object.entries(TITLES).map(([href, title]) => (
          <Link
            key={href}
            href={href}
            aria-current={isCurrent(href)}
            className={`grid h-14 flex-1 place-items-center aria-[current]:font-semibold md:min-w-12 md:flex-none md:justify-items-start ${href === "/scan" ? "max-md:hidden" : ""}`}
          >
            {title}
          </Link>
        ))}
      </div>
      <Link
        href="/settings"
        aria-label="Settings"
        aria-current={isCurrent("/settings")}
        className="absolute top-2 right-5 grid size-12 place-items-center md:static md:mr-18 md:ml-auto"
      >
        <Icon name="gear" />
      </Link>
    </nav>
  );
}

export function Heading() {
  const pathname = usePathname();
  const router = useRouter();

  if (pathname === "/scan") {
    return (
      <Link href="/" className={`${backClass} mb-2 md:hidden`}>
        <Icon name="back" />
        Home
      </Link>
    );
  }
  if (isStep(pathname)) {
    return (
      <Link
        href="/items"
        className={backClass}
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
        {TITLES[pathname as keyof typeof TITLES] ?? "Settings"}
      </span>
    </h1>
  );
}
