"use client";

import { api } from "@/lib/api";
import { useAction } from "@/lib/hooks";
import { isEditable, NEXT_STATUSES } from "@/lib/items";
import type { Item, ItemProps, Status } from "@/lib/types";
import type { ItemDraft } from "./item-form";
import { Button, Dock, ErrorText } from "./ui";

const DOUBLE_TAP_MS = 600;

function useStatusMove({ item, onChange }: ItemProps) {
  const { busy, error, run } = useAction();
  const move = (status: Status) =>
    run(async () => {
      const [moved] = await Promise.all([
        api<Item>(`/items/${item.id}/status`, "POST", { status }),
        new Promise((resolve) => setTimeout(resolve, DOUBLE_TAP_MS)),
      ]);
      onChange(moved);
    });
  return { busy, error, move };
}

export function ArchiveButton(props: ItemProps) {
  const { busy, error, move } = useStatusMove(props);
  return (
    <div>
      <Button
        variant="plain"
        disabled={busy}
        onClick={() => confirm("Archive this item? This can't be undone.") && move("archived")}
      >
        {busy ? "Archiving…" : "Archive"}
      </Button>
      <ErrorText>{error}</ErrorText>
    </div>
  );
}

export function ItemDock({ item, draft, onChange }: ItemProps & { draft: ItemDraft }) {
  const { busy, error, move } = useStatusMove({ item, onChange });
  if (draft.editing) {
    return (
      <Dock
        note={<ErrorText>{draft.error}</ErrorText>}
        under={
          <Button variant="plain" disabled={draft.busy} onClick={draft.cancel}>
            Cancel
          </Button>
        }
      >
        <Button variant="main" disabled={draft.busy} onClick={draft.save}>
          {draft.busy ? "Saving…" : "Save"}
        </Button>
      </Dock>
    );
  }

  const [next, other] = NEXT_STATUSES[item.status] ?? [];
  const edit = isEditable(item) && (
    <Button variant={next ? "plain" : "main"} disabled={busy} onClick={draft.edit}>
      Edit
    </Button>
  );
  if (!next) return edit && <Dock>{edit}</Dock>;
  return (
    <Dock
      note={<ErrorText>{error}</ErrorText>}
      under={
        edit ||
        (other && (
          <Button variant="plain" disabled={busy} onClick={() => move(other[0])}>
            {other[1]}
          </Button>
        ))
      }
    >
      <Button variant="main" disabled={busy} onClick={() => move(next[0])}>
        {busy ? "Saving…" : next[1]}
      </Button>
    </Dock>
  );
}
