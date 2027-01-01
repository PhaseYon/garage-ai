import { fromNow, listed, plural, showDay, showMoment } from "./format";
import type { FullItem, Item, ResearchState, Status } from "./types";

export const STATUS_LABELS = {
  scanned: "Needs details",
  ready: "Ready to export",
  exported: "Exported",
  listed: "Listed",
  sold: "Sold",
  shipped: "Shipped",
  failed: "eBay rejected it",
  ended: "Listing ended",
};

export const CONDITION_LABELS = {
  new: "New sealed",
  open_box: "Open box",
  used: "Used",
  for_parts: "For parts",
};

export const STAGES = ["ready", "exported", "listed", "sold", "shipped"] as const;

const STAGES_DONE: Record<Status, number> = {
  scanned: 0,
  ready: 1,
  exported: 2,
  failed: 2,
  listed: 3,
  ended: 3,
  sold: 4,
  shipped: 5,
};

export const PHOTO = "photo";

const HANDLING_DAYS = 3;
const EDITABLE: Status[] = ["scanned", "ready", "failed", "ended"];
const LATEST = -1;
const EARLIEST = 1;

export const itemName = (item: Item) => item.title ?? item.product_name ?? "New box";

export const boxNames = (items: Item[]) =>
  items.length === 1 && items[0] ? `Box ${items[0].number}` : `${items.length} boxes`;

export const stagesDone = ({ status }: Pick<Item, "status">) => STAGES_DONE[status];

export const isEditable = ({ status }: Item) => EDITABLE.includes(status);

export const isSold = ({ status }: Item) => status === "sold" || status === "shipped";

export const isUnsold = (item: Item) => !isSold(item) && !item.archived_at;

const isDraft = ({ status }: Item) => status === "scanned" || status === "ready";

export const isResearching = (item: Item) =>
  isDraft(item) && (item.research_state === "running" || item.research_state === "waiting");

export const researchFailed = (item: Item) =>
  item.status === "scanned" && item.research_state === "failed";

export const needsName = (item: Item) =>
  item.status === "scanned" && item.research_state === "needs_name";

const isPaused = (item: Item) =>
  item.research_state === "waiting" && Date.parse(item.research_at ?? "") > Date.now();

export const canNameProduct = (item: Item) =>
  isDraft(item) &&
  !item.product_name &&
  (needsName(item) || isPaused(item) || researchFailed(item));

export function sizeText(item: FullItem): string | null {
  const sides = [item.length_inches, item.width_inches, item.height_inches];
  const size = sides.every(Boolean) && `${sides.map(Number).join(" × ")} inches`;
  const weight = item.weight_pounds && plural(Number(item.weight_pounds), "pound");
  return [weight, size].filter(Boolean).join(", ") || null;
}

export const boxPage = (id: string, edit?: string) =>
  `/box?id=${id}${edit === undefined ? "" : `&edit=${encodeURIComponent(edit)}`}`;

export const isUnfinished = (item: Item) =>
  item.status === "scanned" && !item.archived_at && !isResearching(item);

export const needsOnlyPhoto = (item: Item) =>
  item.status === "scanned" && item.missing.join() === PHOTO;

export function finishStep(item: Item): { label: string; href: string } {
  const page = boxPage(item.id);
  if (needsName(item)) return { label: "Name it", href: page };
  if (needsOnlyPhoto(item)) return { label: "Add a photo", href: `${page}#photos` };
  return { label: "Finish", href: canNameProduct(item) ? page : boxPage(item.id, "") };
}

export const missingText = ({ missing }: Item) =>
  listed(missing.map((name) => (/^[a-z]/.test(name) ? `a ${name}` : `“${name}”`)));

const RESEARCH_NOTES: Partial<Record<ResearchState, string>> = {
  waiting: "Waiting to be priced",
  running: "Finding the price…",
  low_confidence: "Check the price. There were few sales to go by",
  needs_name: "Needs a name",
};

export function researchNote(item: Item): string | undefined {
  if (!isDraft(item)) return undefined;
  if (isPaused(item)) {
    return `Pricing paused until ${showMoment(item.research_at ?? "")}, because a price site hit its limit`;
  }
  if (researchFailed(item)) return `Couldn’t price it. ${item.research_error ?? ""}`.trim();
  return RESEARCH_NOTES[item.research_state];
}

export function shipBy({ sold_at }: Item): Date {
  const day = new Date(sold_at ?? 0);
  day.setHours(23, 59, 59);
  for (let left = HANDLING_DAYS; left > 0; ) {
    day.setDate(day.getDate() + 1);
    if (day.getDay() % 6) left -= 1;
  }
  return day;
}

export function shipByText(item: Item, now: number): string {
  const due = shipBy(item);
  return due.getTime() < now ? `Late. Due ${showDay(due)}` : `Ship by ${showDay(due)}`;
}

export const isLate = (item: Item, now: number) =>
  item.status === "sold" && shipBy(item).getTime() < now;

const liveText = (time: string, now: number, past: string) =>
  Date.parse(time) > now ? `Goes live ${fromNow(time, now)}` : `${past} ${fromNow(time, now)}`;

export function statusText(item: Item, now: number): string {
  const { status, listed_at, sold_at, shipped_at } = item;
  if (item.archived_at) return `Archived. ${STATUS_LABELS[status]}`;
  if (isResearching(item)) return researchNote(item) ?? "";
  if (status === "scanned") {
    if (needsName(item) || researchFailed(item)) return researchNote(item) ?? "";
    return item.missing.length ? `Needs ${missingText(item)}` : STATUS_LABELS.scanned;
  }
  if (status === "ready" && item.research_state === "low_confidence") return "Ready. Check the price";
  if (status === "exported" && item.export?.starts_at) {
    return liveText(item.export.starts_at, now, "Should have gone live");
  }
  if (status === "listed" && listed_at) return liveText(listed_at, now, "Listed");
  if (status === "sold" && sold_at) return shipByText(item, now);
  if (status === "shipped" && shipped_at) return `Shipped ${fromNow(shipped_at, now)}`;
  return STATUS_LABELS[status];
}

export const needsAttention = (item: Item, now: number) =>
  !item.archived_at &&
  (item.status === "failed" || researchFailed(item) || needsName(item) || isLate(item, now));

const byStatus = (status: Status, label: string, sort: SortKey = "newest") => ({
  key: status as string,
  label,
  sort,
  matches: (item: Item) => item.status === status && !item.archived_at,
});

export const TABS = [
  {
    key: "all",
    label: "All",
    sort: "newest" as SortKey,
    matches: (item: Item) => !item.archived_at,
  },
  byStatus("scanned", "Needs details"),
  byStatus("ready", "Ready"),
  byStatus("exported", "Exported"),
  byStatus("listed", "Listed", "listed"),
  byStatus("sold", "Sold", "due"),
  byStatus("shipped", "Shipped", "shipped"),
  byStatus("failed", "Rejected"),
  byStatus("ended", "Ended"),
  {
    key: "archived",
    label: "Archived",
    sort: "newest" as SortKey,
    matches: (item: Item) => !!item.archived_at,
  },
];

type Compare = (a: Item, b: Item) => number;

const byValue =
  (value: (item: Item) => number | null, direction: 1 | -1): Compare =>
  (a, b) => {
    const [first, second] = [value(a), value(b)];
    if (first === null || second === null) return Number(first === null) - Number(second === null);
    return direction * (first - second);
  };

const byDate = (name: "created_at" | "listed_at" | "sold_at" | "shipped_at") =>
  byValue((item) => (item[name] ? Date.parse(item[name]) : null), LATEST);

const byPrice = (direction: 1 | -1) =>
  byValue(({ price }) => (price ? Number(price) : null), direction);

export const SORTS = {
  newest: { label: "Newest", compare: byDate("created_at") },
  listed: { label: "Listed date", compare: byDate("listed_at") },
  sold: { label: "Sold date", compare: byDate("sold_at") },
  shipped: { label: "Shipped date", compare: byDate("shipped_at") },
  due: {
    label: "Ship first",
    compare: byValue(
      (item) => (item.status === "sold" && item.sold_at ? Date.parse(item.sold_at) : null),
      EARLIEST,
    ),
  },
  high: { label: "Highest price", compare: byPrice(LATEST) },
  low: { label: "Lowest price", compare: byPrice(EARLIEST) },
};

export type SortKey = "newest" | "listed" | "sold" | "shipped" | "due" | "high" | "low";

export const hasNumber = ({ number }: Item, search: string) =>
  search.replace("#", "") === String(number);

export function matchesSearch(item: Item, search: string): boolean {
  const text = [item.title, item.product_name, item.category, item.brand, item.shelf, item.sku]
    .join(" ")
    .toLowerCase();
  return search
    .toLowerCase()
    .split(/\s+/)
    .every((word) => text.includes(word) || hasNumber(item, word));
}
