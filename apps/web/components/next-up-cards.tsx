"use client";

import Link from "next/link";
import { useState } from "react";
import { plural } from "@/lib/format";
import { useAction } from "@/lib/hooks";
import { useMe } from "@/lib/me";
import { isDoubleTap } from "@/lib/moves";
import { type Card, nextUp } from "@/lib/next-up";
import { attempt } from "@/lib/toasts";
import type { Item } from "@/lib/types";
import { Button, buttonClass, cardClass } from "./ui";

const FIRST_SHOWN = 3;

function NextUpCard({ card, isFirst }: { card: Card; isFirst: boolean }) {
  const { busy, run } = useAction();
  const { title, detail, href, button, run: work } = card;
  const variant = isFirst ? "action" : "card";
  return (
    <li
      className={`${cardClass} relative flex animate-appear items-center justify-between gap-4 p-4! pl-5! lg:flex-col lg:items-start lg:p-6!`}
    >
      <div className="min-w-0">
        <h3 className="line-clamp-2 wrap-anywhere">
          <Link href={href} className="after:absolute after:inset-0 after:rounded-3xl">
            {title}
          </Link>
        </h3>
        <p className="text-soft wrap-anywhere">{detail}</p>
      </div>
      {work ? (
        <Button
          variant={variant}
          className="relative z-10"
          disabled={busy}
          onClick={() => {
            if (!isDoubleTap()) void run(() => attempt(work));
          }}
        >
          {busy ? "Working…" : button}
        </Button>
      ) : (
        <span aria-hidden="true" className={buttonClass(variant)}>
          {button}
        </span>
      )}
    </li>
  );
}

export function NextUp({ items, now }: { items: Item[]; now: number }) {
  const { isOwner } = useMe();
  const [showsAll, setShowsAll] = useState(false);
  const cards = nextUp(items, now).filter(({ isForOwner }) => isOwner || !isForOwner);
  const onEbay = items.filter(({ status, archived_at }) => status === "listed" && !archived_at);
  const more = cards.length - FIRST_SHOWN;
  return (
    <section aria-label="Next up" className="grid gap-3">
      <div className="flex min-h-12 items-center justify-between">
        <h2>{cards.length ? "Next up" : "All caught up"}</h2>
        {more > 0 && (
          <Button variant="plain" className="-mr-2" onClick={() => setShowsAll(!showsAll)}>
            {showsAll ? "Show fewer" : `${more} more`}
          </Button>
        )}
      </div>
      {cards.length ? (
        <ul className="grid gap-3 lg:grid-cols-3">
          {cards.slice(0, showsAll ? undefined : FIRST_SHOWN).map((card, index) => (
            <NextUpCard key={card.key} card={card} isFirst={index === 0} />
          ))}
        </ul>
      ) : (
        <div className="flex flex-wrap items-center gap-x-6 gap-y-3">
          <p className="text-soft">
            {onEbay.length
              ? `${plural(onEbay.length, "box")} on eBay, waiting for a buyer.`
              : "Nothing needs you right now."}
          </p>
          <Link href="/scan" className={buttonClass("action")}>
            Scan another box
          </Link>
        </div>
      )}
    </section>
  );
}
