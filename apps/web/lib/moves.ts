import { api, upload } from "./api";
import { change, read, reload, write } from "./cache";
import { prepareFolder, saveExport } from "./exports";
import { money } from "./format";
import { boxNames, boxPage, stagesDone } from "./items";
import { needsTown, saveGarage } from "./me";
import { madeCents } from "./money";
import { ask, askFor } from "./questions";
import { toast } from "./toasts";
import type { Export, FullItem, Item, Status } from "./types";

export const ITEMS = "/items";
export const EXPORTS = "/exports";
export const DOUBLE_TAP_MS = 350;

const DONE: Record<Status, string> = {
  scanned: "needs details",
  ready: "ready to export",
  exported: "back to exported",
  listed: "listed",
  sold: "sold",
  shipped: "shipped",
  failed: "marked as rejected",
  ended: "marked as ended",
};

export const itemPath = (id: string) => `${ITEMS}/${encodeURIComponent(id)}`;

let lastPress = 0;

export function isDoubleTap(): boolean {
  const sinceLast = Date.now() - lastPress;
  if (sinceLast < DOUBLE_TAP_MS) return true;
  lastPress = Date.now();
  return false;
}

export function saveItems(changed: Item[]): void {
  const fresh = new Map(changed.map((item) => [item.id, item]));
  const list = read<Item[]>(ITEMS);
  if (list) write(ITEMS, list.map((item) => fresh.get(item.id) ?? item));
  for (const item of changed) {
    const open = read<FullItem>(itemPath(item.id));
    if (open) write(itemPath(item.id), { ...open, ...item });
  }
}

export async function saveItem(id: string, changes: object): Promise<FullItem> {
  const item = await change(() => api<FullItem>(itemPath(id), "PATCH", changes));
  saveItems([item]);
  return item;
}

const postRetry = (item: FullItem, action = "") =>
  change(() => api<FullItem>(`${itemPath(item.id)}/retry${action}`, "POST"));

export async function retryPricing(item: FullItem): Promise<void> {
  saveItems([await postRetry(item)]);
}

export async function replaceLabels({ id }: Item, photos: File[]): Promise<void> {
  const labels = await Promise.all(photos.map((photo) => upload(photo)));
  const item = await change(() => api<FullItem>(`${itemPath(id)}/labels`, "PUT", { labels }));
  saveItems([item]);
  toast({
    text: `${boxNames([item])} is being priced from the new label`,
    link: { href: `${boxPage(id)}${item.retry ? "#retry" : ""}`, text: "See it" },
  });
}

export async function swapRetry(item: FullItem): Promise<void> {
  const swap = async () => saveItems([await postRetry(item, "/use")]);
  await swap();
  toast({ text: `${boxNames([item])} has the other answer now`, undo: swap });
}

async function send(items: Item[], guess: Partial<Item>, action: string, body: object) {
  saveItems(items.map((item) => ({ ...item, ...guess })));
  try {
    const ids = items.map(({ id }) => id);
    saveItems(await change(() => api<Item[]>(`${ITEMS}/${action}`, "POST", { ids, ...body })));
  } catch (error) {
    saveItems(items);
    throw error;
  }
}

const move = (items: Item[], status: Status) => send(items, { status }, "status", { status });

async function moveBack(items: Item[], from: Status): Promise<void> {
  const groups = Map.groupBy(items, ({ status }) => status);
  await Promise.all([...groups].map(([status, group]) => move(group, status)));
  const lostDates = items.filter(
    (item) => item.listed_at && stagesDone(item) > stagesDone({ status: from }),
  );
  await Promise.all(
    lostDates.map(({ id, listed_at, sold_at, shipped_at, sold_price, shipping_cost }) =>
      saveItem(id, {
        listed_at,
        ...(sold_at && { sold_at, sold_price, shipping_cost }),
        ...(shipped_at && { shipped_at }),
      }),
    ),
  );
}

function saleLink({ id, shipping_cost }: Item, status: Status) {
  const href = `${boxPage(id)}#sale`;
  if (status === "sold") return { href, text: "Change the price" };
  return status === "shipped" && !shipping_cost ? { href, text: "Add shipping cost" } : undefined;
}

export async function moveItems(items: Item[], status: Status): Promise<void> {
  await move(items, status);
  const [only] = items;
  toast({
    text:
      status === "sold"
        ? `${boxNames(items)} sold. +${money(madeCents(items) / 100)}`
        : `${boxNames(items)} ${DONE[status]}`,
    undo: () => moveBack(items, status),
    link: only && items.length === 1 ? saleLink(only, status) : undefined,
  });
}

export async function archiveItems(items: Item[], archived: boolean): Promise<void> {
  const set = (next: boolean) =>
    send(items, { archived_at: next ? new Date().toISOString() : null }, "archive", {
      archived: next,
    });
  await set(archived);
  toast({
    text: `${boxNames(items)} ${archived ? "archived" : "brought back"}`,
    undo: () => set(!archived),
    link: archived ? { href: "/boxes?show=archived#boxes", text: "See archived" } : undefined,
  });
}

export async function deleteItems(items: Item[]): Promise<boolean> {
  const names = boxNames(items);
  const sure = await ask({
    title: `Delete ${names.toLowerCase()} for good?`,
    text: "The photos, price and history can’t be brought back. To only hide it, archive it instead. Deleting here changes nothing on eBay.",
    yes: "Delete",
  });
  if (!sure) return false;
  const ids = items.map(({ id }) => id);
  await change(() => api(`${ITEMS}/delete`, "POST", { ids }));
  write(ITEMS, read<Item[]>(ITEMS)?.filter(({ id }) => !ids.includes(id)));
  toast({ text: `${names} deleted` });
  return true;
}

export const refreshExports = () => Promise.all([reload(ITEMS), reload(EXPORTS)]);

const askTown = () =>
  askFor({
    title: "Where do you ship from?",
    text: "eBay shows buyers your town and state. You only do this once.",
    field: { label: "Town and state", placeholder: "Springfield, IL", maxLength: 100 },
    yes: "Save and export",
  });

export async function exportItems(items: Item[]): Promise<void> {
  const town = needsTown() ? await askTown() : undefined;
  if (town === null) return;
  const target = await prepareFolder();
  if (town) await saveGarage({ ships_from: town });
  const ids = items.map(({ id }) => id);
  const file = await api<Export>(EXPORTS, "POST", { ids });
  const [saved] = await Promise.all([saveExport(file, items, target), refreshExports()]);
  toast({
    text: `${boxNames(items)} exported. ${saved}`,
    undo: () => undoExport(file),
    link: { href: "/exports", text: "Upload it to eBay" },
  });
}

export async function undoExport({ id }: Export): Promise<void> {
  await api(`${EXPORTS}/${id}`, "DELETE");
  await refreshExports();
}
