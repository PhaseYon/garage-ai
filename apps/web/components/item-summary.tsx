import Image from "next/image";
import Link from "next/link";
import {
  itemName,
  missingForApproval,
  money,
  researchFailed,
  researchNote,
  STATUS_LABELS,
  STATUS_TONES,
} from "@/lib/items";
import type { Item } from "@/lib/types";
import { Badge } from "./ui";

export function StatusBadge({ item }: { item: Item }) {
  return <Badge tone={STATUS_TONES[item.status]}>{STATUS_LABELS[item.status]}</Badge>;
}

export function Price({ item }: { item: Item }) {
  if (!item.price) return <span className="text-muted">No price yet</span>;
  return (
    <span className="tabular-nums">
      <strong className="text-lg">{money(item.price)}</strong>
      {item.payout && (
        <span className="block text-sm text-muted">
          You&apos;d make about {money(item.payout)} before shipping
        </span>
      )}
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
      <span className="size-20 shrink-0 overflow-hidden rounded-xl bg-soft">
        {photo && (
          <Image
            src={`/api/photos/${photo.id}`}
            alt=""
            width={80}
            height={80}
            className="size-full object-cover"
          />
        )}
      </span>
      <span className="grid min-w-0 content-start gap-1 text-sm">
        <span className="break-words text-base font-semibold">{itemName(item)}</span>
        <StatusBadge item={item} />
        {missing && <span className="text-muted">Needs {missing}</span>}
        <ResearchNote item={item} />
        {item.price && <Price item={item} />}
      </span>
    </Link>
  );
}
