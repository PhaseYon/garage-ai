"use client";

import { useNow } from "@/lib/hooks";
import { saveItem } from "@/lib/moves";
import type { Item } from "@/lib/types";
import { cardClass, SaveField } from "./ui";

const plainAmount = (amount: string | null) => amount?.replace(/\.00$/, "") ?? "";

const localDay = (time: string | number) => {
  const day = new Date(time);
  return new Date(day.getTime() - day.getTimezoneOffset() * 60_000).toISOString().slice(0, 10);
};

interface AmountProps {
  item: Item;
  labelClass?: string;
}

export const SoldFor = ({ item, labelClass }: AmountProps) => (
  <SaveField
    label="Sold for"
    labelClass={labelClass}
    inputMode="decimal"
    prefix="$"
    value={plainAmount(item.sold_price ?? item.price)}
    onSave={(sold_price) => saveItem(item.id, { sold_price })}
  />
);

export const ShippingCost = ({ item, labelClass }: AmountProps) => (
  <SaveField
    label="Shipping"
    labelClass={labelClass}
    inputMode="decimal"
    prefix="$"
    placeholder={item.shipping_estimate ? `About ${Number(item.shipping_estimate)}` : "Cost"}
    value={plainAmount(item.shipping_cost)}
    onSave={(shipping_cost) => saveItem(item.id, { shipping_cost })}
  />
);

export function SaleDetails({ item, canEdit }: { item: Item; canEdit: boolean }) {
  const today = localDay(useNow());
  return (
    <section id="sale" className={`${cardClass} grid scroll-mt-4 gap-5`}>
      <h2>The sale</h2>
      <fieldset disabled={!canEdit} className="grid grid-cols-2 gap-x-6 gap-y-5">
        <SoldFor item={item} />
        <ShippingCost item={item} />
        {item.sold_at && (
          <SaveField
            label="Sold on"
            type="date"
            max={today}
            value={localDay(item.sold_at)}
            onSave={async (day) => {
              if (day) await saveItem(item.id, { sold_at: new Date(`${day}T12:00`).toISOString() });
            }}
          />
        )}
      </fieldset>
    </section>
  );
}
