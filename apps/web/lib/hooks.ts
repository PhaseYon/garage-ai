import { useRouter } from "next/navigation";
import { useEffect, useRef, useState, useSyncExternalStore } from "react";
import { errorMessage } from "./api";

const MINUTE = 60_000;
const COUNT_UP_MS = 700;
const TYPING_MS = 300;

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

export function useGoBack() {
  const router = useRouter();
  return (otherwise: string) => {
    if (window.navigation?.canGoBack) router.back();
    else router.replace(otherwise);
  };
}

export function useSettled(value: string): string {
  const [settled, setSettled] = useState(value);
  useEffect(() => {
    const timer = setTimeout(() => setSettled(value), TYPING_MS);
    return () => clearTimeout(timer);
  }, [value]);
  return settled;
}

const neverChanges = () => () => {};

export function useIsPhone() {
  return useBrowserCheck(() => matchMedia("(pointer: coarse)").matches);
}

export function useBrowserCheck(check: () => boolean): boolean {
  return useSyncExternalStore(neverChanges, check, () => false);
}

const everyMinute = (listener: () => void) => {
  const timer = setInterval(listener, MINUTE / 4);
  return () => clearInterval(timer);
};
const thisMinute = () => Math.floor(Date.now() / MINUTE) * MINUTE;

export const useNow = () => useSyncExternalStore(everyMinute, thisMinute, () => 0);

export function useCountUp(target: number): number {
  const [shown, setShown] = useState(target);
  const latest = useRef(target);

  useEffect(() => {
    const from = latest.current;
    const started = performance.now();
    const isStill = matchMedia("(prefers-reduced-motion: reduce)").matches;
    const tick = (time: number) => {
      const progress = isStill ? 1 : Math.min(Math.max(time - started, 0) / COUNT_UP_MS, 1);
      latest.current = from + (target - from) * (1 - (1 - progress) ** 3);
      setShown(latest.current);
      if (progress < 1) frame = requestAnimationFrame(tick);
    };
    let frame = requestAnimationFrame(tick);
    return () => cancelAnimationFrame(frame);
  }, [target]);

  return shown;
}
