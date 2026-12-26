import Image from "next/image";
import Link from "next/link";
import { missingForApproval, money, priceLabel, researchNote, STATUS_LABELS } from "@/lib/items";
import type { Item } from "@/lib/types";

const details = (item: Item) => {
  const missing = item.status === "awaiting_approval" && missingForApproval(item);
  return [
    STATUS_LABELS[item.status],
    item.payout && `You’d make ${money(item.payout)}`,
    missing && `Needs ${missing}`,
    researchNote(item)?.replace(": check the comparables", ""),
  ]
    .filter(Boolean)
    .join(" · ");
};

export function ItemRow({ item, detailed = false }: { item: Item; detailed?: boolean }) {
  const [photo] = item.photos;
  return (
    <Link
      href={`/items/${item.id}`}
      className={`grid grid-cols-[3.5rem_minmax(0,1fr)_auto] gap-x-4 ${detailed ? "py-3" : "h-18 items-center"}`}
    >
      <span
        className={`size-14 overflow-hidden rounded-lg bg-fill ${detailed ? "row-span-3" : ""}`}
      >
        {photo && (
          <Image
            src={`/api/photos/${photo.id}`}
            alt=""
            width={56}
            height={56}
            className="size-full object-cover"
          />
        )}
      </span>
      <span className={detailed ? "line-clamp-2 wrap-anywhere max-md:col-span-2" : "truncate"}>
        {item.title ?? (detailed ? item.upc : "New box")}
      </span>
      <span
        className={`tabular-nums ${detailed ? "max-md:col-start-2" : ""} ${item.price ? "" : "text-soft"}`}
      >
        {priceLabel(item)}
      </span>
      {detailed && (
        <span className="col-span-2 col-start-2 text-soft wrap-anywhere">{details(item)}</span>
      )}
    </Link>
  );
}
