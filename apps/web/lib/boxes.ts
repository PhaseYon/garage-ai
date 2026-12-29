import { useSyncExternalStore } from "react";
import { errorMessage, uploadPhoto } from "./api";
import type { Item } from "./types";

export interface Box {
  item: Item;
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
  const { item, photo } = box;
  put({ ...box, state: "saving" });
  try {
    if (photo) await uploadPhoto(item.id, photo);
    put({ item, state: "saved" });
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
