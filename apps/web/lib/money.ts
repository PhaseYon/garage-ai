import { daysBetween } from "./format";
import type { Item } from "./types";

export type Period = "week" | "month";

export interface Range {
  key: string;
  label: string;
  period: Period;
  from: number;
  to: number;
}

export interface Bar {
  start: number;
  cents: number;
  count: number;
}

const WEEKS = 12;

export const cents = (amount: string | null) => Math.round(Number(amount ?? 0) * 100);

const sum = (amounts: number[]) => amounts.reduce((total, amount) => total + amount, 0);

export const madeCents = (items: Item[]) => sum(items.map(({ payout }) => cents(payout)));

export const soldAt = ({ sold_at }: Item) => Date.parse(sold_at ?? "");

export const soldFor = ({ sold_price, price }: Item) => cents(sold_price ?? price);

export const shippingCents = ({ shipping_cost, shipping_estimate }: Item) =>
  cents(shipping_cost ?? shipping_estimate);

export const feeCents = (item: Item) =>
  soldFor(item) - shippingCents(item) - cents(item.payout);

export function addUp(sold: Item[]) {
  const waits = sold
    .flatMap(({ listed_at, sold_at }) =>
      listed_at && sold_at ? Math.max(daysBetween(listed_at, sold_at), 0) : [],
    )
    .sort((a, b) => a - b);
  return {
    sold: sum(sold.map(soldFor)),
    fees: sum(sold.map(feeCents)),
    shipping: sum(sold.map(shippingCents)),
    made: madeCents(sold),
    typicalWait: waits[Math.floor(waits.length / 2)],
  };
}

export function periodStart(time: number, period: Period, offset = 0): number {
  const day = new Date(time);
  day.setHours(0, 0, 0, 0);
  if (period === "month") day.setMonth(day.getMonth() + offset, 1);
  else day.setDate(day.getDate() - ((day.getDay() + 6) % 7) + offset * 7);
  return day.getTime();
}

export const lastWeeks = (now: number): Range => ({
  key: "weeks",
  label: `Last ${WEEKS} weeks`,
  period: "week",
  from: periodStart(now, "week", 1 - WEEKS),
  to: periodStart(now, "week", 1),
});

export function toRanges(sold: Item[], now: number): Range[] {
  const first = Math.min(now, ...sold.map(soldAt));
  const thisYear = new Date(now).getFullYear();
  const years = Array.from(
    { length: thisYear - new Date(first).getFullYear() + 1 },
    (_, index) => thisYear - index,
  );
  return [
    lastWeeks(now),
    ...years.map((year): Range => ({
      key: String(year),
      label: String(year),
      period: "month",
      from: new Date(year, 0, 1).getTime(),
      to: new Date(year + 1, 0, 1).getTime(),
    })),
    {
      key: "all",
      label: "All time",
      period: "month",
      from: periodStart(first, "month"),
      to: periodStart(now, "month", 1),
    },
  ];
}

export const soldWithin = (sold: Item[], { from, to }: Pick<Range, "from" | "to">) =>
  sold.filter((item) => soldAt(item) >= from && soldAt(item) < to);

export function toBars(sold: Item[], { period, from, to }: Range): Bar[] {
  const bars: Bar[] = [];
  for (let start = from; start < to; start = periodStart(start, period, 1)) {
    const inside = soldWithin(sold, { from: start, to: periodStart(start, period, 1) });
    bars.push({ start, cents: madeCents(inside), count: inside.length });
  }
  return bars;
}
