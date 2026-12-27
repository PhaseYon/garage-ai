import Link from "next/link";
import { itemName, priceLabel, statusText } from "@/lib/items";
import type { Item } from "@/lib/types";
import { Thumbnail } from "./thumbnail";

export function ItemRow({ item }: { item: Item }) {
  return (
    <Link href={`/items/${item.id}`} className="flex items-center gap-4 py-3">
      <Thumbnail item={item} />
      <span className="min-w-0">
        <span className="line-clamp-2 wrap-anywhere">{itemName(item)}</span>
        <span className="block tabular-nums">{priceLabel(item)}</span>
        <span className="block text-soft">{statusText(item)}</span>
      </span>
    </Link>
  );
}
