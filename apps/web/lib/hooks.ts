import { useCallback, useEffect, useRef, useState, useSyncExternalStore } from "react";
import { api, errorMessage } from "./api";

const POLL_MS = 5000;
const cache = new Map<string, unknown>();

export function useApi<T>(path: string, { poll = false } = {}) {
  const [data, setData] = useState(() => cache.get(path) as T | undefined);
  const [error, setError] = useState<string>();
  const latest = useRef(0);

  const update = useCallback(
    (next: T) => {
      latest.current += 1;
      cache.set(path, next);
      setData(next);
      setError(undefined);
    },
    [path],
  );

  const reload = useCallback(() => {
    const started = ++latest.current;
    return api<T>(path).then(
      (next) => {
        if (started === latest.current) update(next);
      },
      (caught: unknown) => {
        if (started === latest.current) setError(errorMessage(caught));
      },
    );
  }, [path, update]);

  useEffect(() => {
    void reload();
    if (!poll) return;
    const refresh = () => {
      if (document.visibilityState === "visible") void reload();
    };
    const timer = setInterval(refresh, POLL_MS);
    document.addEventListener("visibilitychange", refresh);
    return () => {
      clearInterval(timer);
      document.removeEventListener("visibilitychange", refresh);
    };
  }, [reload, poll]);

  return { data, error, update, reload };
}

export function useAction() {
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState<string>();

  const run = async (work: () => Promise<unknown>) => {
    setBusy(true);
    setError(undefined);
    try {
      await work();
    } catch (caught) {
      setError(errorMessage(caught));
    } finally {
      setBusy(false);
    }
  };

  return { busy, error, run, clearError: () => setError(undefined) };
}

const neverChanges = () => () => {};

export function useIsPhone() {
  return useBrowserCheck(() => matchMedia("(pointer: coarse)").matches);
}

export function useBrowserCheck(check: () => boolean): boolean {
  return useSyncExternalStore(neverChanges, check, () => false);
}
