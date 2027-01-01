"use client";

import Link from "next/link";
import type { ReactNode } from "react";
import { money, showDay } from "@/lib/format";
import { boxPage, CONDITION_LABELS, isEditable, sizeText } from "@/lib/items";
import { saveItem } from "@/lib/moves";
import type { FullItem, Item } from "@/lib/types";
import { linkClass, OutsideLink, SaveField } from "./ui";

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

function shippingText({ shipping_estimate, weight_pounds }: FullItem): string {
  if (shipping_estimate) {
    return `About ${money(shipping_estimate)}\nUSPS Ground Advantage, for an average distance. It changes with where the buyer lives.`;
  }
  return weight_pounds
    ? "Too big for USPS, which stops at 70 pounds or 130 inches around. Pick another carrier on eBay."
    : "Not known. Claude found no page with its weight.";
}

export function ShippingDetails({ item, canEdit }: { item: FullItem; canEdit: boolean }) {
  const { size_source: source, weight_pounds } = item;
  const from = source ? (
    <OutsideLink href={source.url}>
      {source.is_exact ? "A page about this product" : "A page about a similar product"}
    </OutsideLink>
  ) : (
    "You typed it"
  );
  return (
    <Details
      title="Shipping"
      rows={[
        ["Cost", shippingText(item)],
        [
          "Packed box",
          sizeText(item) ??
            (canEdit && isEditable(item) && (
              <Link href={boxPage(item.id, "weight")} className={linkClass}>
                Add its weight
              </Link>
            )),
        ],
        ...(weight_pounds ? [["Weight from", from] as [string, ReactNode]] : []),
      ]}
    />
  );
}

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
