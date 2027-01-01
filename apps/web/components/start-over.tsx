"use client";

import Link from "next/link";
import { useAction } from "@/lib/hooks";
import { boxPage, isResearching } from "@/lib/items";
import { retryPricing } from "@/lib/moves";
import { attempt } from "@/lib/toasts";
import type { FullItem, Item } from "@/lib/types";
import { Button, buttonClass } from "./ui";

export function NewLabelsLink({ item, isEditing }: { item: Item; isEditing?: boolean }) {
  return (
    <Link
      href={`/box/labels?id=${item.id}`}
      replace={isEditing}
      className={buttonClass(isEditing ? "pill" : "card")}
    >
      New label photos
    </Link>
  );
}

export function StartOver({ item, isEditing }: { item: FullItem; isEditing?: boolean }) {
  const { busy, run } = useAction();
  const { retry } = item;
  return (
    <>
      {isEditing && retry && (
        <Link href={`${boxPage(item.id)}#retry`} className={buttonClass()}>
          {isResearching(retry) ? "Pricing again…" : "See the retry"}
        </Link>
      )}
      {![item, retry].some((box) => box && isResearching(box)) && (
        <>
          <Button
            variant={isEditing ? "pill" : "card"}
            disabled={busy}
            onClick={() => void run(() => attempt(() => retryPricing(item)))}
          >
            {retry ? "Retry again" : "Retry pricing"}
          </Button>
          <NewLabelsLink item={item} isEditing={isEditing} />
        </>
      )}
    </>
  );
}
