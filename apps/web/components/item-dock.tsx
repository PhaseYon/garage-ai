"use client";

import { api } from "@/lib/api";
import { useAction } from "@/lib/hooks";
import { isApprovable, isEditable, missingForApproval, NEXT_STATUSES } from "@/lib/items";
import type { Item, Status } from "@/lib/types";
import type { ItemDraft } from "./item-form";
import { Button, Dock, ErrorText } from "./ui";

const DOUBLE_TAP_MS = 600;

interface ItemProps {
  item: Item;
  onChange: (item: Item) => void;
}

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

function DraftDock({ item, draft }: { item: Item; draft: ItemDraft }) {
  const { busy, changed, error, save, approve } = draft;
  const missing = missingForApproval(item);
  const saveLabel = busy ? "Saving…" : "Save";

  if (!isApprovable(item)) {
    if (!changed && !busy) return <Dock note={<ErrorText>{error}</ErrorText>} />;
    return (
      <Dock note={<ErrorText>{error}</ErrorText>}>
        <Button variant="dot" disabled={busy} onClick={save}>
          {saveLabel}
        </Button>
      </Dock>
    );
  }
  return (
    <Dock
      note={
        <>
          <ErrorText>{error}</ErrorText>
          {missing && !changed && (
            <p className="text-soft">Needs {missing} before you can approve it.</p>
          )}
        </>
      }
      under={
        changed && (
          <Button variant="plain" disabled={busy} onClick={save}>
            Save changes
          </Button>
        )
      }
    >
      <Button variant="dot" disabled={busy || (!!missing && !changed)} onClick={approve}>
        {busy ? "Saving…" : changed ? "Save and\napprove" : "Approve"}
      </Button>
    </Dock>
  );
}

export function ItemDock({ item, draft, onChange }: ItemProps & { draft: ItemDraft }) {
  const { busy, error, move } = useStatusMove({ item, onChange });
  if (isEditable(item)) return <DraftDock item={item} draft={draft} />;

  const [next, other] = NEXT_STATUSES[item.status] ?? [];
  if (!next) return <Dock />;
  return (
    <Dock
      note={<ErrorText>{error}</ErrorText>}
      under={
        other && (
          <Button variant="plain" disabled={busy} onClick={() => move(other[0])}>
            {other[1]}
          </Button>
        )
      }
    >
      <Button variant="dot" disabled={busy} onClick={() => move(next[0])}>
        {busy ? "Saving…" : next[1].replace("Mark as ", "Mark as\n")}
      </Button>
    </Dock>
  );
}
