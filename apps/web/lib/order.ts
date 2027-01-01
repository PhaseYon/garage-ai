import { createStore, useStore } from "./store";
import type { Item } from "./types";

const order = createStore<string[]>([]);

export const keepOrder = (items: Item[]) => order.set(items.map(({ id }) => id));

export function useNeighbors(item: Item, items: Item[] = []) {
  const kept = useStore(order, (ids) => ids);
  const known = new Set(items.map(({ id }) => id));
  const ids = kept.includes(item.id) ? kept.filter((id) => known.has(id)) : [...known];
  const place = ids.indexOf(item.id);
  return { previous: ids[place - 1], next: ids[place + 1], place: place + 1, count: ids.length };
}
