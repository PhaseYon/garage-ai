import { downloadFile } from "./exports";
import { itemName } from "./items";
import { cents, feeCents, soldFor } from "./money";
import type { Item } from "./types";

const FORMULA = /^[=+\-@\t\r]/;

const text = (value: string | null) => {
  const safe = FORMULA.test(value ?? "") ? `'${value}` : (value ?? "");
  return `"${safe.replaceAll('"', '""')}"`;
};

const day = (time: string | null) => (time ? new Date(time).toLocaleDateString("en-CA") : "");

const amount = (value: number) => (value / 100).toFixed(2);

const COLUMNS: [string, (item: Item) => string][] = [
  ["Box", ({ number }) => String(number)],
  ["SKU", ({ sku }) => text(sku)],
  ["Name", (item) => text(itemName(item))],
  ["Category", ({ category }) => text(category)],
  ["Listed on", ({ listed_at }) => day(listed_at)],
  ["Sold on", ({ sold_at }) => day(sold_at)],
  ["Shipped on", ({ shipped_at }) => day(shipped_at)],
  ["Sold for", (item) => amount(soldFor(item))],
  ["eBay fees (estimate)", (item) => amount(feeCents(item))],
  ["Shipping", ({ shipping_cost }) => (shipping_cost ? amount(cents(shipping_cost)) : "")],
  ["Made", (item) => amount(soldFor(item) - feeCents(item) - cents(item.shipping_cost))],
];

export function downloadSales(sold: Item[], range: string): void {
  const lines = [
    COLUMNS.map(([name]) => name).join(","),
    ...sold.map((item) => COLUMNS.map(([, read]) => read(item)).join(",")),
  ];
  const name = `sales-${range.toLowerCase().replaceAll(" ", "-")}.csv`;
  downloadFile(name, new Blob([`\uFEFF${lines.join("\r\n")}`], { type: "text/csv" }));
}
