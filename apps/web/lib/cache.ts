import { useEffect } from "react";
import { api, errorMessage } from "./api";
import { createStore, useStore } from "./store";

interface Entry {
  data?: unknown;
  error?: string;
  loadedAt?: number;
}

const EMPTY: Entry = {};
const FRESH_MS = 5_000;
const entries = createStore<Record<string, Entry>>({});
const requests = new Map<string, Promise<void>>();
let changes = 0;

const save = (path: string, entry: Entry) => entries.set({ ...entries.get(), [path]: entry });

export const read = <T>(path: string) => entries.get()[path]?.data as T | undefined;

export function write<T>(path: string, data: T): void {
  requests.delete(path);
  save(path, { data, loadedAt: Date.now() });
}

export function reload(path: string): Promise<void> {
  const finish = (entry: Entry) => {
    if (requests.get(path) !== request) return;
    requests.delete(path);
    if (!changes || !read(path)) save(path, entry);
  };
  const request = api(path).then(
    (data) => finish({ data, loadedAt: Date.now() }),
    (error: unknown) => finish({ data: read(path), error: errorMessage(error) }),
  );
  requests.set(path, request);
  return request;
}

export async function change<T>(work: () => Promise<T>): Promise<T> {
  changes += 1;
  try {
    return await work();
  } finally {
    changes -= 1;
  }
}

export function useApi<T>(path: string) {
  const { data, error } = useStore(entries, (all) => all[path] ?? EMPTY);
  useEffect(() => {
    if (!path) return;
    const { loadedAt = 0 } = entries.get()[path] ?? EMPTY;
    if (!requests.has(path) && Date.now() - loadedAt > FRESH_MS) void reload(path);
  }, [path]);
  return { data: data as T | undefined, error };
}

export function usePolling(path: string, pace: number): void {
  useEffect(() => {
    const refresh = () => {
      if (document.visibilityState === "visible") void reload(path);
    };
    const timer = setInterval(refresh, pace);
    document.addEventListener("visibilitychange", refresh);
    return () => {
      clearInterval(timer);
      document.removeEventListener("visibilitychange", refresh);
    };
  }, [path, pace]);
}
