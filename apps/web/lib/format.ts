const DAY_MS = 86_400_000;
const HOUR_MS = 3_600_000;
const MINUTE_MS = 60_000;

const US = "en-US";
const MONEY = new Intl.NumberFormat(US, {
  style: "currency",
  currency: "USD",
  trailingZeroDisplay: "stripIfInteger",
});
const DOLLARS = new Intl.NumberFormat(US, {
  style: "currency",
  currency: "USD",
  maximumFractionDigits: 0,
});
const LIST = new Intl.ListFormat(US);
const DAY = new Intl.DateTimeFormat(US, { weekday: "short", month: "short", day: "numeric" });
const MOMENT = new Intl.DateTimeFormat(US, {
  weekday: "short",
  month: "short",
  day: "numeric",
  hour: "numeric",
  minute: "2-digit",
});
const FROM_NOW = new Intl.RelativeTimeFormat(US, { numeric: "auto" });

type Time = string | number | Date;

export const money = (amount: string | number) => MONEY.format(Number(amount));

export const dollars = (amount: number) => DOLLARS.format(amount);

export const listed = (names: string[]) => LIST.format(names);

export const plural = (count: number, noun: string) =>
  `${count.toLocaleString(US)} ${noun}${count === 1 ? "" : noun.endsWith("x") ? "es" : "s"}`;

export const showDay = (time: Time) => DAY.format(new Date(time));

export const showMoment = (time: Time) => MOMENT.format(new Date(time));

const midnight = (time: Time) => new Date(time).setHours(0, 0, 0, 0);

export const daysBetween = (from: Time, to: Time) =>
  Math.round((midnight(to) - midnight(from)) / DAY_MS);

export function fromNow(time: Time, now: number): string {
  const ahead = new Date(time).getTime() - now;
  if (Math.abs(ahead) < HOUR_MS) return FROM_NOW.format(Math.round(ahead / MINUTE_MS), "minute");
  if (Math.abs(ahead) < DAY_MS) return FROM_NOW.format(Math.round(ahead / HOUR_MS), "hour");
  return FROM_NOW.format(daysBetween(now, time), "day");
}
