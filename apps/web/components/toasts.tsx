"use client";

import Link from "next/link";
import { useEffect, useState } from "react";
import { useStore } from "@/lib/store";
import { attempt, dismiss, type Toast, toasts } from "@/lib/toasts";
import { Icon } from "./icon";

const SHOWN_MS = 4_000;
const SHOWN_TO_ACT_MS = 8_000;
const aboveBottomBar =
  "max-md:in-[:has(.bottom-bar_:is(a,button,label))]:bottom-[calc(9.5rem+env(safe-area-inset-bottom))]";
const actionClass =
  "min-h-11 shrink-0 cursor-pointer content-center font-semibold underline underline-offset-4";

function Message({ toast: { id, text, isError, undo, link } }: { toast: Toast }) {
  const [isHeld, setIsHeld] = useState(false);
  const shownFor = undo || link || isError ? SHOWN_TO_ACT_MS : SHOWN_MS;

  useEffect(() => {
    if (isHeld) return;
    const timer = setTimeout(() => dismiss(id), shownFor);
    return () => clearTimeout(timer);
  }, [id, isHeld, shownFor]);

  return (
    <li
      role={isError ? "alert" : "status"}
      onPointerEnter={() => setIsHeld(true)}
      onPointerLeave={() => setIsHeld(false)}
      onFocus={() => setIsHeld(true)}
      onBlur={() => setIsHeld(false)}
      className="pointer-events-auto flex w-full max-w-xl animate-appear items-center gap-x-5 rounded-2xl bg-ink py-1.5 pr-1.5 pl-5 text-white shadow-[0_0.5rem_2rem_#00000033] [animation-duration:0.25s]"
    >
      <div className="flex min-w-0 flex-1 flex-wrap items-center gap-x-5">
        <span className="min-w-40 flex-1 py-2 wrap-anywhere">{text}</span>
        {link && (
          <Link href={link.href} className={actionClass} onClick={() => dismiss(id)}>
            {link.text}
          </Link>
        )}
        {undo && (
          <button
            type="button"
            className={actionClass}
            onClick={() => {
              dismiss(id);
              void attempt(undo);
            }}
          >
            Undo
          </button>
        )}
      </div>
      <button
        type="button"
        aria-label="Dismiss"
        className="grid size-11 shrink-0 cursor-pointer place-items-center rounded-full"
        onClick={() => dismiss(id)}
      >
        <Icon name="close" className="size-5" />
      </button>
    </li>
  );
}

export function Toasts() {
  const shown = useStore(toasts, (all) => all);
  return (
    <ul
      className={`pointer-events-none fixed inset-x-3 bottom-[calc(5.5rem+env(safe-area-inset-bottom))] z-40 grid justify-items-center gap-2 md:bottom-6 ${aboveBottomBar}`}
    >
      {shown.map((toast) => (
        <Message key={toast.id} toast={toast} />
      ))}
    </ul>
  );
}
