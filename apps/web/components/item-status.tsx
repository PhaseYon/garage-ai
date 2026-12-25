"use client";

import { api } from "@/lib/api";
import { useAction } from "@/lib/hooks";
import { isEditable, NEXT_STATUSES } from "@/lib/items";
import type { Item, Status } from "@/lib/types";
import { Button, ErrorText } from "./ui";

export function ItemStatus({ item, onChange }: { item: Item; onChange: (item: Item) => void }) {
  const { busy, error, run } = useAction();

  const move = (status: Status) =>
    run(async () => onChange(await api<Item>(`/items/${item.id}/status`, "POST", { status })));

  return (
    <div className="flex flex-wrap gap-2 empty:hidden">
      {NEXT_STATUSES[item.status]?.map(([status, label], index) => (
        <Button
          key={status}
          variant={index === 0 ? "primary" : "secondary"}
          disabled={busy}
          onClick={() => move(status)}
        >
          {label}
        </Button>
      ))}
      {isEditable(item) && (
        <Button
          variant="danger"
          disabled={busy}
          onClick={() => confirm("Archive this item? This can't be undone.") && move("archived")}
        >
          Archive
        </Button>
      )}
      <ErrorText>{error}</ErrorText>
    </div>
  );
}
