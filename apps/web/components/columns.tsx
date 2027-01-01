"use client";

import { useState } from "react";
import { money, plural, showDay } from "@/lib/format";
import type { Bar, Period } from "@/lib/money";

const MOST_LABELS = 12;
const MONTH = new Intl.DateTimeFormat("en-US", { month: "short" });
const MONTH_YEAR = new Intl.DateTimeFormat("en-US", { month: "long", year: "numeric" });

const barName = ({ start }: Bar, period: Period) =>
  period === "month" ? MONTH_YEAR.format(start) : `Week of ${showDay(start)}`;

export function Columns({
  title,
  bars,
  period,
  className = "h-24",
}: {
  title: string;
  bars: Bar[];
  period: Period;
  className?: string;
}) {
  const [active, setActive] = useState<number>();
  const highest = Math.max(...bars.map(({ cents }) => cents), 1);
  const shown = active === undefined ? undefined : bars[active];
  const labelEvery = Math.ceil(bars.length / MOST_LABELS);
  const month = (index: number) => MONTH.format(bars[index]?.start);
  const hasLabel = (index: number) =>
    period === "month"
      ? index % labelEvery === 0
      : index === 0 || month(index) !== month(index - 1);

  const step = (by: number) =>
    setActive((current) => Math.min(Math.max((current ?? bars.length) + by, 0), bars.length - 1));

  return (
    <figure className="grid grid-cols-1 gap-2">
      <figcaption className="flex min-h-6 justify-between gap-4 text-soft">
        {shown ? (
          <span aria-live="polite">
            <strong className="font-medium text-ink">{money(shown.cents / 100)}</strong>{" "}
            {barName(shown, period)}, {plural(shown.count, "box")}
          </span>
        ) : (
          title
        )}
      </figcaption>
      <div
        role="group"
        tabIndex={0}
        aria-label={`${title}. Use the arrow keys to read each column.`}
        className={`flex border-b border-line/60 ${className}`}
        onPointerLeave={() => setActive(undefined)}
        onBlur={() => setActive(undefined)}
        onKeyDown={(event) => {
          if (event.key === "ArrowLeft") step(-1);
          if (event.key === "ArrowRight") step(1);
        }}
      >
        {bars.map(({ start, cents }, index) => (
          <div
            key={start}
            aria-hidden="true"
            className="flex h-full min-w-0 flex-1 items-end justify-center px-px"
            onPointerEnter={() => setActive(index)}
            onPointerDown={() => setActive(index)}
          >
            <div
              className={`w-full max-w-6 rounded-t-[4px] transition-[height,background-color] duration-500 ${index === active ? "bg-ink" : "bg-accent"}`}
              style={{ height: cents > 0 ? `max(${(cents / highest) * 100}%, 3px)` : 0 }}
            />
          </div>
        ))}
      </div>
      <div aria-hidden="true" className="flex text-sm/5 text-soft">
        {bars.map(({ start }, index) => (
          <span key={start} className="flex w-0 min-w-0 flex-1 justify-center whitespace-nowrap">
            {hasLabel(index) && month(index)}
          </span>
        ))}
      </div>
      <div className="sr-only">
        <table>
          <caption>{title}</caption>
          <tbody>
            {bars.map((bar) => (
              <tr key={bar.start}>
                <th scope="row">{barName(bar, period)}</th>
                <td>{money(bar.cents / 100)}</td>
              </tr>
            ))}
          </tbody>
        </table>
      </div>
    </figure>
  );
}
