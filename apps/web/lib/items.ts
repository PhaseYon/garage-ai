import type { Item, ResearchState, Status } from "./types";

export const STATUS_LABELS = {
  scanned: "Needs details",
  ready: "Ready to export",
  exported: "Exported",
  listed: "Listed",
  sold: "Sold",
  shipped: "Shipped",
  ended: "Ended",
  failed: "eBay rejected",
  archived: "Archived",
};

export const CONDITION_LABELS = {
  new: "New sealed",
  open_box: "Open box",
  used: "Used",
  for_parts: "For parts",
};

const DRAFTS: Status[] = ["scanned", "ready"];
const EDITABLE: Status[] = [...DRAFTS, "failed", "ended"];

export const NEXT_STATUSES: Partial<Record<Status, [Status, string][]>> = {
  exported: [
    ["listed", "Mark as listed"],
    ["failed", "eBay rejected it"],
  ],
  listed: [
    ["sold", "Mark as sold"],
    ["ended", "Listing ended"],
  ],
  sold: [["shipped", "Mark as shipped"]],
  failed: [["ready", "Export it again"]],
  ended: [["ready", "List it again"]],
  archived: [["scanned", "Unarchive"]],
};

const isDraft = ({ status }: Item) => DRAFTS.includes(status);

export const isReady = ({ status }: Item) => status === "ready";

export const isEditable = ({ status }: Item) => EDITABLE.includes(status);

const missingText = (item: Item) =>
  new Intl.ListFormat("en").format(
    [
      !item.title && "a title",
      !item.category_id && "a category",
      !item.brand && "a brand",
      !item.item_type && "a type",
      ...Object.entries(item.specifics).map(([name, value]) => !value && `“${name}”`),
      !item.photos.length && "a photo",
    ].filter((missing) => missing !== false),
  );

export const researchFailed = (item: Item) =>
  item.status === "scanned" && item.research_state === "failed";

export const needsName = (item: Item) =>
  item.status === "scanned" && item.research_state === "needs_name";

const RESEARCH_NOTES: Partial<Record<ResearchState, string>> = {
  waiting: "Waiting for research",
  running: "Researching…",
  low_confidence: "Low confidence: check the reasoning",
  needs_name: "Needs a product name",
};

const PAUSE_TIME = new Intl.DateTimeFormat("en", {
  weekday: "short",
  hour: "numeric",
  minute: "2-digit",
});

const isPaused = (item: Item) =>
  item.research_state === "waiting" && Date.parse(item.research_at ?? "") > Date.now();

export const canNameProduct = (item: Item) =>
  isDraft(item) &&
  !item.product_name &&
  (needsName(item) || isPaused(item) || researchFailed(item));

export function researchNote(item: Item): string | undefined {
  if (!isDraft(item)) return undefined;
  if (isPaused(item)) {
    return `Paused until ${PAUSE_TIME.format(Date.parse(item.research_at ?? ""))}: a site hit its limit`;
  }
  if (researchFailed(item)) return `Research failed: ${item.research_error ?? "unknown reason"}`;
  return RESEARCH_NOTES[item.research_state];
}

export const isResearching = (item: Item) =>
  isDraft(item) &&
  (item.research_state === "running" || item.research_state === "waiting");

export function statusText(item: Item): string {
  const missing = item.status === "scanned" && item.price && missingText(item);
  const note = researchNote(item)?.split(": ")[0];
  return [
    missing ? `Needs ${missing}` : !(note && item.status === "scanned") && STATUS_LABELS[item.status],
    note,
  ]
    .filter(Boolean)
    .join(" · ");
}

export function priceLabel(item: Item): string {
  if (item.price) return money(item.price);
  if (isResearching(item)) return isPaused(item) ? "Paused" : "Pricing…";
  return researchFailed(item) ? "Failed" : "No price";
}

const byStatus = (status: Status, label = STATUS_LABELS[status]) => ({
  key: status as string,
  label,
  matches: (item: Item) => item.status === status,
});

export const ALL = {
  key: "all",
  label: "All items",
  matches: (item: Item) => item.status !== "archived",
};

export const FILTERS = [
  ALL,
  byStatus("ready"),
  { key: "research_failed", label: "Research failed", matches: researchFailed },
  { key: "needs_name", label: "Needs a product name", matches: needsName },
  byStatus("sold", "To ship"),
  { key: "researching", label: "Researching", matches: isResearching },
  {
    ...byStatus("scanned"),
    matches: (item: Item) =>
      item.status === "scanned" && !isResearching(item) && !researchFailed(item) && !needsName(item),
  },
  byStatus("exported"),
  byStatus("listed"),
  byStatus("shipped"),
  byStatus("ended"),
  byStatus("failed"),
  byStatus("archived"),
];

const byPrice = (direction: 1 | -1) => (a: Item, b: Item) =>
  a.price && b.price
    ? direction * (Number(a.price) - Number(b.price))
    : Number(!a.price) - Number(!b.price);

export const NEWEST = {
  key: "newest",
  label: "Newest first",
  compare: (a: Item, b: Item) => Date.parse(b.created_at) - Date.parse(a.created_at),
};

export const SORTS = [
  NEWEST,
  { key: "highest", label: "Highest price", compare: byPrice(-1) },
  { key: "lowest", label: "Lowest price", compare: byPrice(1) },
];

export const isSold = ({ status }: Item) => status === "sold" || status === "shipped";

export const isUnsold = (item: Item) => !isSold(item) && item.status !== "archived";

export function payoutTotal(items: Item[]): string {
  const cents = items.reduce((sum, { payout }) => sum + Math.round(Number(payout ?? 0) * 100), 0);
  return `$${Math.round(cents / 100).toLocaleString("en-US")}`;
}

export const itemName = (item: Item) => item.title ?? item.product_name ?? "New box";

export const money = (amount: string) =>
  `${amount.startsWith("-") ? "-" : ""}$${amount.replace("-", "").replace(/\.00$/, "")}`;

export const plural = (count: number, noun: string) => `${count} ${count === 1 ? noun : `${noun}s`}`;
