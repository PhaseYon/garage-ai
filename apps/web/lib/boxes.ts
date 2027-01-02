import { api, errorMessage, keepTrying, uploadLabels, uploadPhoto } from "./api";
import { read, reload } from "./cache";
import { openStore, settled } from "./database";
import { GARAGE_HEADER } from "./garage";
import { ME } from "./me";
import { ITEMS } from "./moves";
import { createStore, useStore } from "./store";
import type { FullItem, Me } from "./types";

interface NewBox {
  garage: string;
  labels?: Blob[];
  product_name?: string;
  shelf?: string;
}

export interface SavedBox extends NewBox {
  id: string;
  photo?: Blob;
  number?: number;
  state: "saving" | "saved" | "failed";
  error?: string;
  isRestored?: boolean;
}

const boxes = createStore<SavedBox[]>([]);
let isSending = false;

const find = (id: string) => boxes.get().find((box) => box.id === id);

const isUnsent = ({ number, photo }: SavedBox) => number === undefined || !!photo;

const newId = () =>
  Array.from(crypto.getRandomValues(new Uint8Array(16)), (byte) =>
    byte.toString(16).padStart(2, "0"),
  )
    .join("")
    .replace(/(.{8})(.{4})(.{4})(.{4})/, "$1-$2-$3-$4-");

async function store(box: SavedBox): Promise<void> {
  const stored = await openStore("boxes");
  await (isUnsent(box) ? settled(stored.put(box, box.id)) : settled(stored.delete(box.id)));
}

async function isStored(id: string): Promise<boolean> {
  return !!(await settled((await openStore("boxes")).count(id)));
}

function update(id: string, changes: Partial<SavedBox>): void {
  boxes.set(boxes.get().map((box) => (box.id === id ? { ...box, ...changes } : box)));
  const box = find(id);
  if (box) void store(box).catch(() => undefined);
}

const forget = (id: string) => boxes.set(boxes.get().filter((box) => box.id !== id));

async function sendBox(id: string): Promise<void> {
  try {
    for (let box = find(id); box && isUnsent(box); box = find(id)) {
      const { garage, labels = [], product_name, shelf, photo } = box;
      const headers = { [GARAGE_HEADER]: garage };
      if (box.number === undefined) {
        const uploaded = await uploadLabels(labels, headers);
        const scan = { id, labels: uploaded, product_name, shelf };
        const { number } = await keepTrying(() =>
          api<FullItem>("/items/scan", "POST", scan, headers),
        );
        update(id, { number, labels: undefined });
        void reload(ITEMS);
      } else if (photo) {
        await uploadPhoto(id, photo, headers);
        if (find(id)?.photo === photo) update(id, { photo: undefined });
        void reload(ITEMS);
      }
    }
    update(id, { state: "saved", error: undefined });
  } catch (error) {
    update(id, { state: "failed", error: errorMessage(error) });
  }
}

const takeTurns = (work: () => Promise<void>) =>
  navigator.locks ? navigator.locks.request("boxes", work) : work();

async function sendBoxes(): Promise<void> {
  if (isSending) return;
  isSending = true;
  const nextBox = () => boxes.get().find(({ state }) => state === "saving");
  await takeTurns(async () => {
    for (let box = nextBox(); box; box = nextBox()) {
      if (box.isRestored && !(await isStored(box.id))) forget(box.id);
      else await sendBox(box.id);
    }
  });
  isSending = false;
}

export function startBox(box: NewBox): string {
  const id = newId();
  boxes.set([...boxes.get(), { ...box, id, state: "saving" }]);
  update(id, {});
  void sendBoxes();
  return id;
}

export function addPhoto(id: string, photo: Blob): void {
  update(id, { photo, state: "saving" });
  void sendBoxes();
}

export function retryBoxes(): void {
  boxes
    .get()
    .filter(({ state }) => state === "failed")
    .forEach(({ id }) => update(id, { state: "saving" }));
  void sendBoxes();
}

export async function discardBox(id: string): Promise<void> {
  forget(id);
  await settled((await openStore("boxes")).delete(id));
}

export async function restoreBoxes(): Promise<void> {
  const mine = read<Me>(ME)?.garages.map(({ garage }) => garage.id) ?? [];
  const stored = await settled((await openStore("boxes")).getAll() as IDBRequest<SavedBox[]>);
  const lost = stored.filter(({ id, garage }) => mine.includes(garage) && !find(id));
  boxes.set([
    ...lost.map((box): SavedBox => ({ ...box, state: "saving", isRestored: true })),
    ...boxes.get(),
  ]);
  void sendBoxes();
}

export const useBoxes = () => useStore(boxes, (all) => all);
