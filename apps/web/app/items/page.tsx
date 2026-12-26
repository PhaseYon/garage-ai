"use client";

import { useSearchParams } from "next/navigation";
import { Suspense, useState } from "react";
import { ExportButton } from "@/components/export-button";
import { ItemSummary } from "@/components/item-summary";
import { ActionBar, Button, Card, ErrorText } from "@/components/ui";
import { api } from "@/lib/api";
import { useAction, useApi } from "@/lib/hooks";
import { isBatchApprovable, itemName, plural, researchFailed, STATUS_LABELS } from "@/lib/items";
import type { Item, Status } from "@/lib/types";

const FILTERS: { key: string; label: string; matches: (item: Item) => boolean }[] = [
  { key: "all", label: "All", matches: (item) => item.status !== "archived" },
  { key: "research_failed", label: "Research failed", matches: researchFailed },
  ...(Object.keys(STATUS_LABELS) as Status[]).map((status) => ({
    key: status,
    label: STATUS_LABELS[status],
    matches: (item: Item) => item.status === status,
  })),
];

const showStage = (key: string) => window.history.replaceState(null, "", `?stage=${key}`);

function Items() {
  const stage = useSearchParams().get("stage") ?? "all";
  const { data: items, error, reload } = useApi<Item[]>("/items", { poll: true });
  const approving = useAction();
  const [ticked, setTicked] = useState<ReadonlySet<string>>(new Set());

  if (!items) return error ? <ErrorText>{error}</ErrorText> : <p>Loading…</p>;

  const filters = FILTERS.map((filter) => ({
    ...filter,
    count: items.filter(filter.matches).length,
  }));
  const current = filters.find(({ key }) => key === stage) ?? filters[0];
  const shown = items.filter((item) => current?.matches(item));
  const approvable = shown.filter(isBatchApprovable);
  const confident = approvable.filter((item) => item.research_state !== "low_confidence");
  const selected = approvable.filter((item) => ticked.has(item.id));
  const skipped = approvable.length - confident.length;
  const allTicked = confident.length > 0 && confident.every((item) => ticked.has(item.id));

  const toggle = (id: string) => {
    const next = new Set(ticked);
    if (!next.delete(id)) next.add(id);
    setTicked(next);
  };

  const approve = () =>
    approving.run(async () => {
      await api("/items/approve", "POST", { ids: selected.map((item) => item.id) });
      setTicked(new Set());
      await reload();
    });

  return (
    <>
      <ErrorText>{error}</ErrorText>
      <ExportButton
        count={items.filter((item) => item.status === "approved").length}
        onExported={reload}
      />
      <div role="group" aria-label="Filter by stage" className="-mx-4 flex gap-2 overflow-x-auto px-4 [scrollbar-width:none] sm:mx-0 sm:flex-wrap sm:px-0">
        {filters
          .filter(({ key, count }) => count > 0 || key === "all" || key === stage)
          .map(({ key, label, count }) => (
            <Button
              key={key}
              aria-pressed={key === current?.key}
              className="shrink-0 text-sm"
              onClick={() => showStage(key)}
            >
              {label} {count}
            </Button>
          ))}
      </div>
      {shown.length === 0 ? (
        <Card>
          <p className="text-muted">Nothing here yet. Boxes you scan show up here.</p>
        </Card>
      ) : (
        <Card>
          {confident.length > 0 && (
            <label className="flex min-h-11 items-center gap-3 border-b border-line pb-3">
              <input
                type="checkbox"
                className="size-5 shrink-0 accent-accent"
                checked={allTicked}
                onChange={() =>
                  setTicked(new Set(allTicked ? [] : confident.map((item) => item.id)))
                }
              />
              Select all to approve
              {skipped > 0 && <span className="text-muted">(skips {skipped} low confidence)</span>}
            </label>
          )}
          <ul className="-my-3 divide-y divide-line">
            {shown.map((item) => (
              <li key={item.id} className="flex">
                {approvable.length > 0 && (
                  <span className="flex w-8 shrink-0 justify-start">
                    {isBatchApprovable(item) && (
                      <label className="-ml-3 flex w-11 items-center justify-center">
                        <input
                          type="checkbox"
                          className="size-5 shrink-0 accent-accent"
                          aria-label={`Select ${itemName(item)}`}
                          checked={ticked.has(item.id)}
                          onChange={() => toggle(item.id)}
                        />
                      </label>
                    )}
                  </span>
                )}
                <ItemSummary item={item} />
              </li>
            ))}
          </ul>
        </Card>
      )}
      {(selected.length > 0 || approving.error) && (
        <ActionBar>
          <ErrorText>{approving.error}</ErrorText>
          {selected.length > 0 && (
            <Button variant="primary" disabled={approving.busy} onClick={approve}>
              Approve {plural(selected.length, "item")}
            </Button>
          )}
        </ActionBar>
      )}
    </>
  );
}

export default function ItemsPage() {
  return (
    <>
      <h1 className="text-2xl font-bold">Items</h1>
      <Suspense>
        <Items />
      </Suspense>
    </>
  );
}
