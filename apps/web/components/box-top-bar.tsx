"use client";

import Link from "next/link";
import { useRouter } from "next/navigation";
import { useEffect, useEffectEvent } from "react";
import { useGoBack } from "@/lib/hooks";
import { boxPage } from "@/lib/items";
import { useNeighbors } from "@/lib/order";
import type { Item } from "@/lib/types";
import { Icon } from "./icon";
import { ItemMenu } from "./item-actions";
import { buttonClass } from "./ui";

function Neighbor({ id, label, icon }: { id?: string; label: string; icon: "previous" | "next" }) {
  const className = buttonClass("icon");
  if (!id) {
    return (
      <span
        aria-hidden="true"
        className={`${className} cursor-default! text-line hover:bg-transparent!`}
      >
        <Icon name={icon} />
      </span>
    );
  }
  return (
    <Link replace href={boxPage(id)} aria-label={label} className={className}>
      <Icon name={icon} />
    </Link>
  );
}

export function BoxTopBar({
  item,
  items,
  canEdit,
}: {
  item: Item;
  items?: Item[];
  canEdit: boolean;
}) {
  const router = useRouter();
  const goBack = useGoBack();
  const { previous, next, place, count } = useNeighbors(item, items);

  const onKey = useEffectEvent((event: KeyboardEvent) => {
    const isBusy = (event.target as HTMLElement).closest("input, textarea, select, dialog, [popover]");
    const id = { ArrowLeft: previous, ArrowRight: next }[event.key];
    if (id && !isBusy && !event.altKey && !event.metaKey) router.replace(boxPage(id));
  });
  useEffect(() => {
    const listen = (event: KeyboardEvent) => onKey(event);
    document.addEventListener("keydown", listen);
    return () => document.removeEventListener("keydown", listen);
  }, []);

  return (
    <div className="-mx-3 flex min-h-14 items-center">
      <Link
        href="/boxes"
        className="flex min-h-12 items-center gap-2 px-3"
        onClick={(event) => {
          event.preventDefault();
          goBack("/boxes");
        }}
      >
        <Icon name="back" />
        Back
      </Link>
      <span className="ml-auto text-soft tabular-nums">{count > 1 && `${place} of ${count}`}</span>
      {count > 1 && (
        <>
          <Neighbor id={previous} label="Previous box" icon="previous" />
          <Neighbor id={next} label="Next box" icon="next" />
        </>
      )}
      {canEdit && <ItemMenu items={[item]} onDelete={() => router.replace("/boxes")} />}
    </div>
  );
}
