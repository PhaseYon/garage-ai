import type { Tone } from "@/components/ui";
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

export const STATUS_TONES: Record<Status, Tone> = {
  scanned: "todo",
  photographed: "todo",
  awaiting_approval: "todo",
  approved: "good",
  exported: "good",
  listed: "good",
  sold: "good",
  shipped: "quiet",
  ended: "quiet",
  failed: "bad",
  archived: "quiet",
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

export const isDraft = ({ status }: Item) => DRAFTS.includes(status);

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

export const itemName = (item: Item) => item.title ?? item.upc;

export const money = (amount: string) =>
  amount.startsWith("-") ? `-$${amount.slice(1)}` : `$${amount}`;

export const plural = (count: number, noun: string) => `${count} ${count === 1 ? noun : `${noun}s`}`;
