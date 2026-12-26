import { useSyncExternalStore } from "react";
import { api, errorMessage, uploadPhoto } from "./api";
import type { Condition, Item } from "./types";

export interface Box {
  item: Item;
  condition: Condition;
  photo?: File;
}

type SavedBox = Box & { state: "saving" | "saved" | "failed"; error?: string };

let boxes: SavedBox[] = [];
const listeners = new Set<() => void>();

function put(box: SavedBox): void {
  boxes = [...boxes.filter(({ item }) => item.id !== box.item.id), box];
  listeners.forEach((listener) => listener());
}

export async function saveBox(box: Box): Promise<void> {
  const { item, condition, photo } = box;
  put({ ...box, state: "saving" });
  try {
    if (condition !== item.condition) await api(`/items/${item.id}`, "PATCH", { condition });
    if (photo) await uploadPhoto(item.id, photo);
    put({ item, condition, state: "saved" });
  } catch (error) {
    put({ ...box, state: "failed", error: errorMessage(error) });
  }
}

const subscribe = (listener: () => void) => {
  listeners.add(listener);
  return () => listeners.delete(listener);
};
const current = () => boxes;

export const useBoxes = () => useSyncExternalStore(subscribe, current, current);
