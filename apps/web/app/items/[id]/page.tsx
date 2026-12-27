"use client";

import { useParams } from "next/navigation";
import { ArchiveButton, ItemDock } from "@/components/item-dock";
import { ItemForm, OwnPrice, useItemDraft } from "@/components/item-form";
import { ItemPhotos } from "@/components/item-photos";
import { ItemResearch } from "@/components/item-research";
import { ProductName } from "@/components/product-name";
import { BigNumber, Content, ErrorText, StatusText } from "@/components/ui";
import { useApi } from "@/lib/hooks";
import { canNameProduct, isEditable, itemName, money, priceLabel, STATUS_LABELS } from "@/lib/items";
import type { Item } from "@/lib/types";

function ItemDetail({ item, error, onChange }: { item: Item; error?: string; onChange: (item: Item) => void }) {
  const draft = useItemDraft(item, onChange);
  return (
    <>
      <Content className="lg:grid-cols-2 lg:grid-rows-[auto_auto_auto_1fr] lg:gap-x-16">
        <header className="lg:col-span-2">
          <ErrorText>{error}</ErrorText>
          <h1 className="wrap-anywhere">{itemName(item)}</h1>
          <p className="text-soft wrap-anywhere">
            {STATUS_LABELS[item.status]} · {item.upc} ·{" "}
            <span className="whitespace-nowrap">{item.sku}</span>
          </p>
          {canNameProduct(item) && <ProductName item={item} onChange={onChange} />}
          {item.price ? (
            <div className="pt-4">
              <BigNumber>{money(item.price)}</BigNumber>
            </div>
          ) : (
            <p className="pt-4 text-2xl font-light text-soft">{priceLabel(item)}</p>
          )}
          {item.payout && <p>You’d make about {money(item.payout)} before shipping</p>}
          <StatusText>{draft.changed && "Not saved yet."}</StatusText>
          <div className="max-w-sm pt-6">
            <OwnPrice item={item} draft={draft} />
          </div>
        </header>
        <ItemPhotos item={item} onChange={onChange} />
        <ItemForm item={item} draft={draft} />
        <ItemResearch item={item} onChange={onChange} />
        {isEditable(item) && <ArchiveButton item={item} onChange={onChange} />}
      </Content>
      <ItemDock item={item} draft={draft} onChange={onChange} />
    </>
  );
}

export default function ItemPage() {
  const { id } = useParams<{ id: string }>();
  const { data: item, error, update } = useApi<Item>(`/items/${id}`, { poll: true });

  if (item) return <ItemDetail item={item} error={error} onChange={update} />;
  return (
    <Content>{error ? <ErrorText>{error}</ErrorText> : <StatusText>Loading…</StatusText>}</Content>
  );
}
