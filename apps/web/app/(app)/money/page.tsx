"use client";

import Link from "next/link";
import { useSearchParams } from "next/navigation";
import { Suspense } from "react";
import { Columns } from "@/components/columns";
import { RankedBars, type Row } from "@/components/ranked-bars";
import { SalesList } from "@/components/sales-list";
import { BigNumber, Button, buttonClass, LoadingRows, Page, tabClass } from "@/components/ui";
import { useApi } from "@/lib/cache";
import { money, plural } from "@/lib/format";
import { useNow } from "@/lib/hooks";
import { isSold, isUnsold, SORTS, TABS } from "@/lib/items";
import { useMe } from "@/lib/me";
import { addUp, madeCents, soldWithin, toBars, toRanges } from "@/lib/money";
import { ITEMS } from "@/lib/moves";
import { downloadSales } from "@/lib/sales-file";
import type { Item } from "@/lib/types";

const TOP = 6;

function byCategory(sold: Item[]): Row[] {
  const groups = Map.groupBy(sold, ({ category }) => category?.split(" > ").at(-1) ?? "No category");
  const rows = [...groups]
    .map(([name, items]) => ({ name, cents: madeCents(items), count: items.length }))
    .sort((a, b) => b.cents - a.cents);
  const rest = rows.slice(TOP);
  if (!rest.length) return rows;
  return [
    ...rows.slice(0, TOP),
    {
      name: "Everything else",
      cents: rest.reduce((sum, { cents }) => sum + cents, 0),
      count: rest.reduce((sum, { count }) => sum + count, 0),
    },
  ];
}

const stillToCome = (items: Item[]): Row[] =>
  TABS.filter(({ key }) => ["listed", "exported", "ready", "scanned"].includes(key))
    .map(({ key, label, matches }) => {
      const inside = items.filter((item) => isUnsold(item) && matches(item));
      const href = `/boxes?show=${key}#boxes`;
      return { name: label, cents: madeCents(inside), count: inside.length, href };
    })
    .filter(({ count }) => count)
    .reverse();

function Stat({ name, children }: { name: string; children: string }) {
  return (
    <div>
      <dt className="text-soft">{name}</dt>
      <dd className="text-2xl font-light">{children}</dd>
    </div>
  );
}

function Sales({ items, now }: { items: Item[]; now: number }) {
  const params = useSearchParams();
  const { canEdit } = useMe();
  const sold = items.filter(isSold).sort(SORTS.sold.compare);
  const ranges = toRanges(sold, now);
  const range = ranges.find(({ key }) => key === params.get("range")) ?? ranges[0];
  if (!range) return null;

  const inside = soldWithin(sold, range);
  const total = addUp(inside);
  const unknown = inside.filter(({ shipping_cost }) => !shipping_cost).length;
  const categories = byCategory(inside);
  const waiting = stillToCome(items);

  return (
    <>
      <nav aria-label="Dates" className="hide-scrollbar -mx-5 -mb-4 flex gap-1 overflow-x-auto px-5 md:mx-0 md:px-0">
        {ranges.map(({ key, label }) => (
          <button
            key={key}
            type="button"
            aria-current={key === range.key ? "true" : undefined}
            className={tabClass}
            onClick={() => window.history.replaceState(null, "", `/money?range=${key}`)}
          >
            {label}
          </button>
        ))}
      </nav>
      {inside.length === 0 ? (
        <p className="text-soft">Nothing sold in this time. Pick another one above.</p>
      ) : (
        <>
          <section aria-label="What you made" className="grid grid-cols-1 gap-8">
            <div>
              <BigNumber>{money(total.made / 100)}</BigNumber>
              <p>made from {plural(inside.length, "box")}</p>
              {unknown > 0 && (
                <p className="text-soft">
                  {unknown === inside.length
                    ? "Shipping is only an estimate so far. Add what it really cost below."
                    : `${plural(unknown, "box")} ${unknown === 1 ? "has" : "have"} only an estimated shipping cost. Add the real one below.`}
                </p>
              )}
            </div>
            <dl className="grid grid-cols-2 gap-x-6 gap-y-5 md:grid-cols-5">
              <Stat name="Sold for">{money(total.sold / 100)}</Stat>
              <Stat name="eBay’s fees, about">{money(total.fees / 100)}</Stat>
              <Stat name="Shipping">{money(total.shipping / 100)}</Stat>
              <Stat name="Made per box">{money(Math.round(total.made / inside.length) / 100)}</Stat>
              {total.typicalWait !== undefined && (
                <Stat name="Usually sells">
                  {total.typicalWait ? `in ${plural(total.typicalWait, "day")}` : "the same day"}
                </Stat>
              )}
            </dl>
            <Columns
              title={`Made each ${range.period}`}
              bars={toBars(sold, range)}
              period={range.period}
              className="h-32 md:h-44"
            />
          </section>
          <div className="grid gap-10 lg:grid-cols-2 lg:gap-16">
            {categories.length > 1 && <RankedBars title="What makes you the most" rows={categories} />}
            {waiting.length > 0 && <RankedBars title="Still to come" rows={waiting} />}
          </div>
          <section className="grid grid-cols-1 gap-4">
            <div className="flex flex-wrap items-center justify-between gap-3">
              <h2>Sales</h2>
              <Button onClick={() => downloadSales(inside, range.label)}>Download for taxes</Button>
            </div>
            <SalesList key={range.key} sold={inside} canEdit={canEdit} />
          </section>
        </>
      )}
    </>
  );
}

function Money() {
  const { data: items, error } = useApi<Item[]>(ITEMS);
  const now = useNow();
  const waiting = items ? stillToCome(items) : [];
  return (
    <Page title="Money">
      {!items ? (
        <LoadingRows error={error} />
      ) : items.some(isSold) ? (
        <Sales items={items} now={now} />
      ) : (
        <>
          <section className="grid justify-items-start gap-4">
            <h2>Nothing sold yet</h2>
            <p className="max-w-md text-soft">
              Mark a box sold when eBay tells you, and this page adds up what you made, what eBay took
              and what sells best.
            </p>
            <Link href="/boxes?show=listed#boxes" className={buttonClass()}>
              See listed boxes
            </Link>
          </section>
          {waiting.length > 0 && <RankedBars title="Still to come" rows={waiting} />}
        </>
      )}
    </Page>
  );
}

export default function MoneyPage() {
  return (
    <Suspense>
      <Money />
    </Suspense>
  );
}
