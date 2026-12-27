import type { Condition, Item, Status } from "./types";

export const STATUS_LABELS: Record<Status, string> = {
  scanned: "Needs photo",
  photographed: "Needs details",
  awaiting_approval: "To approve",
  approved: "Approved",
  exported: "Exported",
  listed: "Listed",
  sold: "Sold",
  shipped: "Shipped",
  ended: "Ended",
  failed: "eBay rejected",
  archived: "Archived",
};

export const CONDITION_LABELS: Record<Condition, string> = {
  new: "New sealed",
  open_box: "Open box",
  used: "Used",
  for_parts: "For parts",
};

const DRAFTS: Status[] = ["scanned", "photographed", "awaiting_approval"];
const APPROVABLE: Status[] = ["awaiting_approval", "failed", "ended"];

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
};

const isDraft = ({ status }: Item) => DRAFTS.includes(status);

export const isApprovable = ({ status }: Item) => APPROVABLE.includes(status);

export const isEditable = (item: Item) =>
  isDraft(item) || isApprovable(item) || item.status === "approved";

export const missingForApproval = (item: Item) =>
  new Intl.ListFormat("en").format(
    [
      !item.title && "a title",
      !item.category_id && "a category",
      !item.price && "a price",
    ].filter((missing) => missing !== false),
  );

export const isBatchApprovable = (item: Item) =>
  item.status === "awaiting_approval" && !missingForApproval(item);

export const researchFailed = (item: Item) => isDraft(item) && item.research_state === "failed";

export const needsName = (item: Item) => isDraft(item) && item.research_state === "needs_name";

const PAUSE_TIME = new Intl.DateTimeFormat("en", {
  weekday: "short",
  hour: "numeric",
  minute: "2-digit",
});

const isPaused = (item: Item) =>
  item.research_state === "waiting" && Date.parse(item.research_at ?? "") > Date.now();

export const canNameProduct = (item: Item) =>
  isDraft(item) &&
  item.photos.length > 0 &&
  (needsName(item) || (isPaused(item) && !item.product_name));

export function researchNote(item: Item): string | null {
  if (!isDraft(item) || !item.photos.length) return null;
  switch (item.research_state) {
    case "pending":
      return null;
    case "waiting":
      return isPaused(item)
        ? `Paused until ${PAUSE_TIME.format(Date.parse(item.research_at ?? ""))}: a site hit its limit`
        : "Waiting for research";
    case "running":
      return "Researching…";
    case "low_confidence":
      return "Low confidence: check the reasoning";
    case "needs_name":
      return "Needs a product name";
    case "failed":
      return `Research failed: ${item.research_error ?? "unknown reason"}`;
    case "ready":
      return null;
  }
}

export const isResearching = (item: Item) =>
  isDraft(item) &&
  item.photos.length > 0 &&
  (item.research_state === "running" || item.research_state === "waiting");

export function statusText(item: Item): string {
  const missing = item.status === "awaiting_approval" && missingForApproval(item);
  const note = researchNote(item)?.split(": ")[0];
  return [
    !(note && item.status === "photographed") && STATUS_LABELS[item.status],
    missing && `Needs ${missing}`,
    note,
  ]
    .filter(Boolean)
    .join(" · ");
}

export const priceLabel = (item: Item) =>
  item.price
    ? money(item.price)
    : isResearching(item)
      ? isPaused(item)
        ? "Paused"
        : "Pricing…"
      : researchFailed(item)
        ? "Failed"
        : "No price";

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
  byStatus("awaiting_approval"),
  { key: "research_failed", label: "Research failed", matches: researchFailed },
  { key: "needs_name", label: "Needs a product name", matches: needsName },
  byStatus("approved", "Ready to export"),
  byStatus("sold", "To ship"),
  { key: "researching", label: "Researching", matches: isResearching },
  byStatus("scanned"),
  {
    ...byStatus("photographed"),
    matches: (item: Item) =>
      item.status === "photographed" && !isResearching(item) && !researchFailed(item) && !needsName(item),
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

const AGO = new Intl.RelativeTimeFormat("en", { numeric: "auto" });

export function timeAgo(date: string): string {
  const minutes = Math.floor((Date.now() - Date.parse(date)) / 60_000);
  if (minutes < 1) return "Just now";
  if (minutes < 60) return AGO.format(-minutes, "minute");
  if (minutes < 24 * 60) return AGO.format(-Math.floor(minutes / 60), "hour");
  return AGO.format(-Math.floor(minutes / (24 * 60)), "day");
}

export const isSold = ({ status }: Item) => status === "sold" || status === "shipped";

export const isUnsold = (item: Item) => !isSold(item) && item.status !== "archived";

export function payoutTotal(items: Item[]): string {
  const cents = items.reduce((sum, { payout }) => sum + Math.round(Number(payout ?? 0) * 100), 0);
  return `$${Math.round(cents / 100).toLocaleString("en-US")}`;
}

export const itemName = (item: Item) => item.title ?? item.product_name ?? item.upc;

export const money = (amount: string) =>
  `${amount.startsWith("-") ? "-" : ""}$${amount.replace("-", "").replace(/\.00$/, "")}`;

export const plural = (count: number, noun: string) => `${count} ${count === 1 ? noun : `${noun}s`}`;
