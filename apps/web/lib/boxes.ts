import { useSyncExternalStore } from "react";
import { api, errorMessage, upload, uploadPhoto } from "./api";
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
      if (!saved.itemId) {
        const box =
          "labels" in saved.box
            ? { labels: await Promise.all(saved.box.labels.map(upload)) }
            : saved.box;
        const { id } = await api<Item>("/items/scan", "POST", box);
        update(key, { itemId: id, box: { labels: [] } });
      } else if (saved.photo) {
        await uploadPhoto(saved.itemId, saved.photo);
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
