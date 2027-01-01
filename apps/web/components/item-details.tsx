"use client";

import type { ReactNode } from "react";
import { showDay } from "@/lib/format";
import { CONDITION_LABELS } from "@/lib/items";
import { saveItem } from "@/lib/moves";
import type { FullItem, Item } from "@/lib/types";
import { SaveField } from "./ui";

function Details({ title, rows }: { title: string; rows: [string, ReactNode][] }) {
  return (
    <section className="grid gap-2">
      <h2>{title}</h2>
      <dl className="grid content-start">
        {rows.map(([name, value]) => (
          <div
            key={name}
            className="grid grid-cols-[8rem_minmax(0,1fr)] gap-x-4 border-b border-fill py-3"
          >
            <dt className="text-soft">{name}</dt>
            <dd className="whitespace-pre-line wrap-anywhere">{value || "–"}</dd>
          </div>
        ))}
      </dl>
    </section>
  );
}

export const ListingDetails = ({ item }: { item: FullItem }) => (
  <Details
    title="The listing"
    rows={[
      ["Condition", CONDITION_LABELS[item.condition]],
      ["Brand", item.brand],
      ["Type", item.item_type],
      ...Object.entries(item.specifics),
      ["Category", item.category],
      ["Description", item.description],
    ]}
  />
);

export const BoxDetails = ({ item, canEdit }: { item: Item; canEdit: boolean }) => (
  <Details
    title="The box"
    rows={[
      [
        "Shelf",
        <fieldset key="shelf" disabled={!canEdit} className="-my-3">
          <SaveField
            label="Shelf"
            labelClass="sr-only"
            className="border-transparent"
            placeholder="Where it’s stored"
            maxLength={40}
            value={item.shelf ?? ""}
            onSave={(shelf) => saveItem(item.id, { shelf })}
          />
        </fieldset>,
      ],
      ["On eBay orders", item.sku],
      ["Scanned", showDay(item.created_at)],
    ]}
  />
);
