import Image from "next/image";
import Link from "next/link";
import {
  itemName,
  missingForApproval,
  money,
  researchFailed,
  researchNote,
  STATUS_LABELS,
} from "@/lib/items";
import type { Item } from "@/lib/types";

export function Price({ item }: { item: Item }) {
  if (!item.price) return <span className="text-muted">No price yet</span>;
  return (
    <span className="tabular-nums">
      <strong>{money(item.price)}</strong>
      {item.payout && <span className="text-muted"> · you&apos;d make {money(item.payout)}</span>}
    </span>
  );
}

export function ResearchNote({ item }: { item: Item }) {
  const note = researchNote(item);
  if (!note) return null;
  return (
    <span className={`break-words ${researchFailed(item) ? "text-danger" : "text-muted"}`}>
      {note}
    </span>
  );
}

export function ItemSummary({ item }: { item: Item }) {
  const [photo] = item.photos;
  const missing = item.status === "awaiting_approval" && missingForApproval(item);
  return (
    <Link href={`/items/${item.id}`} className="flex min-w-0 flex-1 gap-3 py-3">
      <span className="size-16 shrink-0 overflow-hidden rounded-lg bg-page">
        {photo && (
          <Image
            src={`/api/photos/${photo.id}`}
            alt=""
            width={64}
            height={64}
            className="size-full object-cover"
          />
        )}
      </span>
      <span className="grid min-w-0 content-start text-sm">
        <span className="break-words text-base font-medium">{itemName(item)}</span>
        <span className="text-muted">{STATUS_LABELS[item.status]}</span>
        {missing && <span className="text-muted">Needs {missing}</span>}
        <ResearchNote item={item} />
        {item.price && <Price item={item} />}
      </span>
    </Link>
  );
}
