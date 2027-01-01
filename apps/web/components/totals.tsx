"use client";

import Link from "next/link";
import { dollars, plural } from "@/lib/format";
import { useCountUp } from "@/lib/hooks";
import { isSold, isUnsold } from "@/lib/items";
import { useMe } from "@/lib/me";
import { lastWeeks, madeCents, periodStart, soldAt, toBars } from "@/lib/money";
import type { Item } from "@/lib/types";
import { Columns } from "./columns";
import { linkClass } from "./ui";

const MONTH = new Intl.DateTimeFormat("en-US", { month: "long" });

function Total({ cents, children }: { cents: number; children: React.ReactNode }) {
  const shown = useCountUp(cents / 100);
  return (
    <div>
      <p className="-ml-0.5 text-5xl/14 font-light tracking-tight md:text-6xl/18">{dollars(shown)}</p>
      <p className="text-soft">{children}</p>
    </div>
  );
}

function Goal({ made, goal }: { made: number; goal: number }) {
  const share = Math.min(made / goal, 1);
  return (
    <div className="grid gap-2 pt-3">
      <div
        role="meter"
        aria-label="Monthly goal"
        aria-valuemin={0}
        aria-valuemax={goal}
        aria-valuenow={Math.min(made, goal)}
        className="h-2 max-w-72 overflow-hidden rounded-full bg-ink/12"
      >
        <div
          className="h-full rounded-full bg-accent transition-[width] duration-700"
          style={{ width: `${share * 100}%` }}
        />
      </div>
      <p className="text-soft">
        {share === 1 ? `You passed your ${dollars(goal)} goal` : `${dollars(goal - made)} to your goal`}
      </p>
    </div>
  );
}

export function Totals({ items, now }: { items: Item[]; now: number }) {
  const { garage, isOwner } = useMe();
  const unsold = items.filter(isUnsold);
  const sold = items.filter(isSold);
  const made = madeCents(sold.filter((item) => soldAt(item) >= periodStart(now, "month")));
  const goal = Number(garage?.monthly_goal ?? 0);

  return (
    <section
      aria-label="Money"
      className="grid grid-cols-2 items-start gap-x-4 md:grid-cols-[auto_auto_minmax(0,1fr)] md:gap-x-16"
    >
      <Total cents={madeCents(unsold)}>
        waiting in {plural(unsold.length, "box")}
      </Total>
      <div>
        <Total cents={made}>made in {MONTH.format(now)}</Total>
        {goal > 0 && <Goal made={made / 100} goal={goal} />}
        {!goal && isOwner && sold.length > 0 && (
          <Link href="/settings#goal" className={linkClass}>
            Set a goal
          </Link>
        )}
      </div>
      {sold.length > 0 && (
        <div className="w-full max-w-md justify-self-end max-lg:hidden">
          <Columns
            title="Made each week"
            bars={toBars(sold, lastWeeks(now))}
            period="week"
            className="h-20"
          />
        </div>
      )}
    </section>
  );
}
