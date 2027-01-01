"use client";

import Link from "next/link";
import { useState } from "react";
import { money, showDay } from "@/lib/format";
import { boxPage, itemName } from "@/lib/items";
import { feeCents } from "@/lib/money";
import type { Item } from "@/lib/types";
import { ShippingCost, SoldFor } from "./sale-details";
import { Thumbnail } from "./thumbnail";
import { Button } from "./ui";

const PAGE = 20;
const columns =
  "md:grid-cols-[minmax(0,1fr)_7rem_6rem_7rem_6rem] md:items-center md:gap-x-6 lg:grid-cols-[minmax(0,1fr)_8rem_7rem_8rem_7rem]";

export function SalesList({ sold, canEdit }: { sold: Item[]; canEdit: boolean }) {
  const [shown, setShown] = useState(PAGE);
  return (
    <div>
      <div aria-hidden="true" className={`hidden border-b border-line/60 pb-2 text-soft md:grid ${columns}`}>
        <span>Box</span>
        <span>Sold for</span>
        <span className="text-right">eBay’s fees</span>
        <span>Shipping</span>
        <span className="text-right">You made</span>
      </div>
      <ul>
        {sold.slice(0, shown).map((item) => (
          <li
            key={item.id}
            className={`grid grid-cols-3 gap-x-5 gap-y-3 border-b border-fill py-5 md:py-3 ${columns}`}
          >
            <Link href={boxPage(item.id)} className="col-span-3 flex items-center gap-4 md:col-span-1">
              <Thumbnail item={item} className="size-14" />
              <span className="min-w-0">
                <span className="line-clamp-1 wrap-anywhere">{itemName(item)}</span>
                <span className="block text-soft">{item.sold_at && showDay(item.sold_at)}</span>
              </span>
            </Link>
            <fieldset disabled={!canEdit} className="contents">
              <SoldFor item={item} labelClass="md:sr-only" />
              <p className="text-right tabular-nums max-md:hidden">{money(feeCents(item) / 100)}</p>
              <ShippingCost item={item} labelClass="md:sr-only" />
            </fieldset>
            <p className="tabular-nums md:text-right">
              <span className="block text-soft md:hidden">You made</span>
              <span className="block content-center font-medium max-md:min-h-12">
                {money(item.payout ?? 0)}
              </span>
            </p>
          </li>
        ))}
      </ul>
      {sold.length > shown && (
        <Button className="mx-auto mt-6 flex" onClick={() => setShown(shown + PAGE)}>
          Show more
        </Button>
      )}
    </div>
  );
}
