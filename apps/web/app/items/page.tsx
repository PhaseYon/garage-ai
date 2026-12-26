"use client";

import Link from "next/link";
import { useSearchParams } from "next/navigation";
import { type ReactNode, Suspense, useEffect, useRef, useState } from "react";
import { ItemRow } from "@/components/item-row";
import { Button, checkboxClass, Content, Dock, ErrorText, linkClass, StatusText } from "@/components/ui";
import { api } from "@/lib/api";
import { saveExport, writableFolder } from "@/lib/exports";
import { useAction, useApi } from "@/lib/hooks";
import { FILTERS, isBatchApprovable, itemName, plural } from "@/lib/items";
import type { Export, Item } from "@/lib/types";

const showStage = (key: string) => window.history.replaceState(null, "", `?stage=${key}`);

function Items() {
  const stage = useSearchParams().get("stage") ?? "all";
  const { data: items, error, reload } = useApi<Item[]>("/items", { poll: true });
  const action = useAction();
  const [result, setResult] = useState<ReactNode>();
  const [ticked, setTicked] = useState<ReadonlySet<string>>(new Set());

  const currentFilter = useRef<HTMLButtonElement>(null);
  const loaded = !!items;

  useEffect(() => {
    currentFilter.current?.scrollIntoView({ block: "nearest", inline: "center" });
  }, [stage, loaded]);

  if (!items) {
    return (
      <>
        <Content>{error ? <ErrorText>{error}</ErrorText> : <StatusText>Loading…</StatusText>}</Content>
        <Dock />
      </>
    );
  }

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
    action.run(async () => {
      await api("/items/approve", "POST", { ids: selected.map((item) => item.id) });
      setTicked(new Set());
      await reload();
      setResult(
        <>
          Approved {plural(selected.length, "item")}.{" "}
          <Link
            href="/items?stage=approved"
            className={linkClass}
            onClick={() => setResult(undefined)}
          >
            Export
          </Link>
        </>,
      );
    });

  const exportItems = () =>
    action.run(async () => {
      const folder = await writableFolder();
      const created = await api<Export>("/exports", "POST");
      void reload();
      setResult(
        <>
          {await saveExport(created, folder)}{" "}
          <Link href="/exports" className={linkClass}>
            How to upload it
          </Link>
        </>,
      );
    });

  const mainButton = (label: string, busyLabel: string, onClick: () => void) => (
    <Button variant="dot" disabled={action.busy} onClick={onClick}>
      {action.busy ? busyLabel : label}
    </Button>
  );

  return (
    <>
      <Content className="gap-y-4">
        <div
          role="group"
          aria-label="Filter by stage"
          className="-mx-8 flex gap-6 overflow-x-auto px-8 [scrollbar-width:none] md:mx-0 md:flex-wrap md:gap-x-8 md:gap-y-0 md:px-0"
        >
          {filters
            .filter(({ key, count }) => count > 0 || key === "all" || key === stage)
            .map(({ key, label, count }) => (
              <Button
                key={key}
                ref={key === current?.key ? currentFilter : undefined}
                variant="plain"
                aria-pressed={key === current?.key}
                className="shrink-0 whitespace-nowrap tabular-nums aria-pressed:font-semibold aria-pressed:text-ink"
                onClick={() => showStage(key)}
              >
                {label} {count}
              </Button>
            ))}
        </div>
        <ErrorText>{action.error ?? error}</ErrorText>
        <StatusText>{result}</StatusText>
        {shown.length === 0 && <p className="text-soft">Nothing here.</p>}
        {confident.length > 0 && (
          <label className="flex min-h-12 cursor-pointer items-center gap-4">
            <input
              type="checkbox"
              className={checkboxClass}
              checked={allTicked}
              onChange={() => setTicked(new Set(allTicked ? [] : confident.map((item) => item.id)))}
            />
            <span>
              Select all to approve
              {skipped > 0 && <span className="text-soft"> (skips {skipped} low confidence)</span>}
            </span>
          </label>
        )}
        <ul>
          {shown.map((item) => (
            <li key={item.id} className="flex">
              {approvable.length > 0 && (
                <span className="flex w-10 shrink-0">
                  {isBatchApprovable(item) && (
                    <label className="-ml-3 flex w-12 cursor-pointer justify-center pt-7">
                      <input
                        type="checkbox"
                        className={checkboxClass}
                        aria-label={`Select ${itemName(item)}`}
                        checked={ticked.has(item.id)}
                        onChange={() => toggle(item.id)}
                      />
                    </label>
                  )}
                </span>
              )}
              <div className="min-w-0 flex-1">
                <ItemRow item={item} detailed />
              </div>
            </li>
          ))}
        </ul>
      </Content>
      {selected.length > 0 ? (
        <Dock>{mainButton(`Approve\n${plural(selected.length, "item")}`, "Saving…", approve)}</Dock>
      ) : current?.key === "approved" && shown.length > 0 ? (
        <Dock>{mainButton(`Export\n${plural(shown.length, "item")}`, "Making\nfile…", exportItems)}</Dock>
      ) : (
        <Dock />
      )}
    </>
  );
}

export default function ItemsPage() {
  return (
    <Suspense>
      <Items />
    </Suspense>
  );
}
