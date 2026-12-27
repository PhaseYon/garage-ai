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

export function researchNote(item: Item): string | null {
  if (!isDraft(item)) return null;
  switch (item.research_state) {
    case "pending":
      return item.photos.length ? "Research queued" : null;
    case "running":
      return "Researching…";
    case "low_confidence":
      return "Low confidence: check the comparables";
    case "failed":
      return `Research failed: ${item.research_error ?? "unknown reason"}`;
    case "ready":
      return null;
  }
}

const isResearching = (item: Item) => isDraft(item) && item.research_state === "running";

export const priceLabel = (item: Item) =>
  item.price ? money(item.price) : isResearching(item) ? "Pricing…" : researchFailed(item) ? "Failed" : "No price";

const byStatus = (status: Status, label = STATUS_LABELS[status]) => ({
  key: status as string,
  label,
  matches: (item: Item) => item.status === status,
});

const TASKS = [
  {
    key: "to_finish",
    label: "To finish",
    matches: (item: Item) =>
      ["scanned", "photographed"].includes(item.status) && !isResearching(item),
  },
  byStatus("awaiting_approval"),
  byStatus("approved", "Ready to export"),
  byStatus("sold", "To ship"),
];

const ALL = {
  key: "all",
  label: "All items",
  matches: (item: Item) => item.status !== "archived",
};

const FAILED = { key: "research_failed", label: "Research failed", matches: researchFailed };

export const HOME_LINES = [...TASKS, FAILED, ALL];

export const FILTERS = [
  ALL,
  ...TASKS,
  FAILED,
  ...(Object.keys(STATUS_LABELS) as Status[])
    .filter((status) => !TASKS.some(({ key }) => key === status))
    .map((status) => byStatus(status)),
];

export const isSold = ({ status }: Item) => status === "sold" || status === "shipped";

export const isUnsold = (item: Item) => !isSold(item) && item.status !== "archived";

export function payoutTotal(items: Item[]): string {
  const cents = items.reduce((sum, { payout }) => sum + Math.round(Number(payout ?? 0) * 100), 0);
  return `$${Math.round(cents / 100).toLocaleString("en-US")}`;
}

export const itemName = (item: Item) => item.title ?? item.upc;

export const money = (amount: string) =>
  `${amount.startsWith("-") ? "-" : ""}$${amount.replace("-", "").replace(/\.00$/, "")}`;

export const plural = (count: number, noun: string) => `${count} ${count === 1 ? noun : `${noun}s`}`;
