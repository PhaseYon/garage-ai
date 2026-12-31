import { useSyncExternalStore } from "react";
import { api, errorMessage } from "./api";
import type { Item } from "./types";

type NewBox = { labels: File[] } | { product_name: string };

interface SavedBox {
  key: number;
  box: NewBox;
  photo?: File;
  itemId?: string;
  state: "saving" | "saved" | "failed";
  error?: string;
}

let boxes: SavedBox[] = [];
const listeners = new Set<() => void>();

const find = (key: number) => boxes.find((saved) => saved.key === key);

function update(key: number, changes: Partial<SavedBox>): void {
  boxes = boxes.map((saved) => (saved.key === key ? { ...saved, ...changes } : saved));
  listeners.forEach((listener) => listener());
}

export function startBox(box: NewBox): number {
  const key = boxes.length;
  boxes = [...boxes, { key, box, state: "failed" }];
  void saveBox(key);
  return key;
}

export function addPhoto(key: number, photo: File): void {
  update(key, { photo });
  void saveBox(key);
}

export async function saveBox(key: number): Promise<void> {
  if (find(key)?.state === "saving") return;
  update(key, { state: "saving", error: undefined });
  try {
    for (let saved = find(key); saved && (!saved.itemId || saved.photo); saved = find(key)) {
      const form = new FormData();
      if (!saved.itemId) {
        if ("labels" in saved.box) saved.box.labels.forEach((label) => form.append("label", label));
        else form.append("product_name", saved.box.product_name);
        const { id } = await api<Item>("/items/scan", "POST", form);
        update(key, { itemId: id, box: { labels: [] } });
      } else if (saved.photo) {
        form.append("file", saved.photo);
        await api(`/items/${saved.itemId}/photos`, "POST", form);
        update(key, { photo: undefined });
      }
    }
    update(key, { state: "saved" });
  } catch (error) {
    update(key, { state: "failed", error: errorMessage(error) });
  }
}

const subscribe = (listener: () => void) => {
  listeners.add(listener);
  return () => listeners.delete(listener);
};
const current = () => boxes;

export const useBoxes = () => useSyncExternalStore(subscribe, current, current);
