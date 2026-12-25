"use client";

import Link from "next/link";
import { useParams, useRouter } from "next/navigation";
import { ItemForm } from "@/components/item-form";
import { ItemPhotos } from "@/components/item-photos";
import { ItemResearch } from "@/components/item-research";
import { ItemStatus } from "@/components/item-status";
import { ErrorText, linkClass } from "@/components/ui";
import { useApi } from "@/lib/hooks";
import { itemName, STATUS_LABELS } from "@/lib/items";
import type { Item } from "@/lib/types";

export default function ItemPage() {
  const { id } = useParams<{ id: string }>();
  const router = useRouter();
  const { data: item, error, update } = useApi<Item>(`/items/${id}`, { poll: true });

  return (
    <>
      <Link
        href="/items"
        className={`${linkClass} -my-3 flex min-h-11 w-fit items-center`}
        onClick={(event) => {
          if (window.history.length < 2) return;
          event.preventDefault();
          router.back();
        }}
      >
        Back
      </Link>
      <ErrorText>{error}</ErrorText>
      {item ? (
        <>
          <header>
            <h1 className="break-words text-2xl font-semibold">{itemName(item)}</h1>
            <p className="text-muted">{STATUS_LABELS[item.status]}</p>
            <p className="break-words font-mono text-sm text-muted">
              {item.upc} · {item.sku}
            </p>
          </header>
          <ItemPhotos item={item} onChange={update} />
          <ItemForm item={item} onChange={update} />
          <ItemResearch item={item} onChange={update} />
          <ItemStatus item={item} onChange={update} />
        </>
      ) : (
        !error && <p>Loading…</p>
      )}
    </>
  );
}
