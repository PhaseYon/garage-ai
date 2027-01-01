"use client";

import { useEffect, useEffectEvent, useRef, useState } from "react";
import { keepOrder } from "@/lib/order";
import type { Item } from "@/lib/types";
import { BoxRow, type Picking } from "./box-row";
import { Button } from "./ui";

const PAGE = 40;
const shownBefore = new Map<string, number>();

function ShowMore({ onShow }: { onShow: () => void }) {
  const button = useRef<HTMLButtonElement>(null);
  const show = useEffectEvent(onShow);

  useEffect(() => {
    if (!button.current) return;
    const observer = new IntersectionObserver(([entry]) => entry?.isIntersecting && show(), {
      rootMargin: "800px",
    });
    observer.observe(button.current);
    return () => observer.disconnect();
  }, []);

  return (
    <Button ref={button} className="mx-auto mt-6 flex" onClick={onShow}>
      Show more
    </Button>
  );
}

export function BoxList({
  view,
  items,
  ...row
}: {
  view: string;
  items: Item[];
  now: number;
  canEdit: boolean;
  picking: Picking;
}) {
  const [shown, setShown] = useState(() => shownBefore.get(view) ?? PAGE);
  const showMore = () => {
    shownBefore.set(view, shown + PAGE);
    setShown(shown + PAGE);
  };
  return (
    <>
      <ul>
        {items.slice(0, shown).map((item) => (
          <BoxRow key={item.id} item={item} onOpen={() => keepOrder(items)} {...row} />
        ))}
      </ul>
      {items.length > shown && <ShowMore key={shown} onShow={showMore} />}
    </>
  );
}
