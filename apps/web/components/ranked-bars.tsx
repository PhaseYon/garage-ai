import Link from "next/link";
import { dollars, plural } from "@/lib/format";

export interface Row {
  name: string;
  cents: number;
  count: number;
  href?: string;
}

export function RankedBars({ title, rows }: { title: string; rows: Row[] }) {
  const highest = Math.max(...rows.map(({ cents }) => cents), 1);
  return (
    <section className="grid content-start gap-4">
      <h2>{title}</h2>
      <ul className="grid gap-4">
        {rows.map(({ name, cents, count, href }) => (
          <li key={name} className="relative grid grid-cols-[minmax(0,1fr)_auto] gap-x-4 gap-y-1">
            <span className="line-clamp-1 wrap-anywhere">
              {href ? (
                <Link href={href} className="underline-offset-4 after:absolute after:inset-0 hover:underline">
                  {name}
                </Link>
              ) : (
                name
              )}
            </span>
            <span className="text-right tabular-nums">{dollars(cents / 100)}</span>
            <span aria-hidden="true" className="flex items-center">
              <span
                className="h-2.5 rounded-r-[4px] bg-accent"
                style={{ width: `max(${(Math.max(cents, 0) / highest) * 100}%, 2px)` }}
              />
            </span>
            <span className="text-right text-sm/5 text-soft tabular-nums">{plural(count, "box")}</span>
          </li>
        ))}
      </ul>
    </section>
  );
}
