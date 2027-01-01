import { errorMessage } from "./api";
import { createStore } from "./store";

const MOST_SHOWN = 2;

export interface Toast {
  id: number;
  text: string;
  isError?: boolean;
  undo?: () => Promise<unknown>;
  link?: { href: string; text: string };
}

export const toasts = createStore<Toast[]>([]);

let lastId = 0;

export function toast(message: Omit<Toast, "id">): void {
  lastId += 1;
  const errors = toasts.get().filter(({ isError }) => isError);
  toasts.set([...errors, { id: lastId, ...message }].slice(-MOST_SHOWN));
}

export const dismiss = (id: number) => toasts.set(toasts.get().filter((shown) => shown.id !== id));

export async function attempt(work: () => Promise<unknown>): Promise<void> {
  try {
    await work();
  } catch (error) {
    toast({ text: errorMessage(error), isError: true });
  }
}
