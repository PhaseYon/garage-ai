"use client";

import Link from "next/link";
import { useSearchParams } from "next/navigation";
import { type ReactNode, Suspense, useState } from "react";
import { FilterMenu } from "@/components/filter-menu";
import { ItemTable } from "@/components/item-table";
import { Button, checkboxClass, ErrorText, linkClass, Message, StatusText } from "@/components/ui";
import { api } from "@/lib/api";
import { saveExport, writableFolder } from "@/lib/exports";
import { useAction, useApi } from "@/lib/hooks";
import { ALL, FILTERS, isBatchApprovable, isSold, isUnsold, NEWEST, payoutTotal, plural, SORTS } from "@/lib/items";
import type { Export, Item } from "@/lib/types";

function Dashboard() {
  const params = useSearchParams();
  const { data: items, error, reload } = useApi<Item[]>("/items", { poll: true });
  const action = useAction();
  const retrying = useAction();
  const [result, setResult] = useState<ReactNode>();
  const [ticked, setTicked] = useState<ReadonlySet<string>>(new Set());

  const filter = FILTERS.find(({ key }) => key === params.get("show")) ?? ALL;
  const sort = SORTS.find(({ key }) => key === params.get("sort")) ?? NEWEST;

  if (!items) {
    return error ? (
      <>
        <Message title="Can’t load your items">
          Nothing is lost. Check that the app is running.
        </Message>
        <Button
          variant="main"
          className="mx-8 mb-8 max-md:w-auto md:mx-0"
          disabled={retrying.busy}
          onClick={() => retrying.run(reload)}
        >
          {retrying.busy ? "Trying…" : "Try again"}
        </Button>
      </>
    ) : (
      <div className="px-8 md:px-0">
        <StatusText>Loading your items…</StatusText>
      </div>
    );
  }
  if (items.length === 0) {
    return <Message title="No boxes yet">Scan one to see what you’d make</Message>;
  }

  const show = (key: string, by: string = sort.key) => {
    setTicked(new Set());
    setResult(undefined);
    window.history.replaceState(null, "", `/boxes?show=${key}&sort=${by}`);
  };

  const shown = items.filter(filter.matches).sort(sort.compare);
  const approving = filter.key === "awaiting_approval";
  const approvable = approving ? shown.filter(isBatchApprovable) : [];
  const confident = approvable.filter((item) => item.research_state !== "low_confidence");
  const selected = approvable.filter((item) => ticked.has(item.id));
  const allTicked = confident.length > 0 && confident.every((item) => ticked.has(item.id));
  const sold = items.filter(isSold);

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
          <button
            type="button"
            className={`cursor-pointer ${linkClass}`}
            onClick={() => show("approved")}
          >
            Export
          </button>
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

  const main =
    selected.length > 0
      ? { label: `Approve ${plural(selected.length, "item")}`, busy: "Saving…", run: approve }
      : filter.key === "approved" && shown.length > 0
        ? { label: `Export ${plural(shown.length, "item")}`, busy: "Making file…", run: exportItems }
        : undefined;

  const filterLabel = [
    filter !== ALL && `${filter.label} (${shown.length})`,
    sort !== NEWEST && sort.label,
  ]
    .filter(Boolean)
    .join(" · ");

  return (
    <>
      <div className="grid flex-1 grid-cols-1 content-start gap-4 px-8 pb-8 md:col-span-2 md:gap-6 md:p-0">
        <div className="flex flex-wrap items-center justify-between gap-x-8 gap-y-4">
          <p>
            <span className="block text-3xl font-light tabular-nums">
              {payoutTotal(items.filter(isUnsold))}
            </span>
            You’d make this, before shipping
            {sold.length > 0 && (
              <span className="text-soft max-md:block">
                {" "}
                {payoutTotal(sold)} from {sold.length} sold so far
              </span>
            )}
          </p>
          <FilterMenu
            label={filterLabel || "Filter"}
            groups={[
              {
                title: "Sort by",
                choices: SORTS,
                value: sort.key,
                onPick: (key) => show(filter.key, key),
              },
              {
                title: "Show",
                choices: FILTERS.map((choice) => ({
                  ...choice,
                  count: items.filter(choice.matches).length,
                }))
                  .filter(({ key, count }) => count > 0 || key === ALL.key || key === filter.key)
                  .map(({ key, label, count }) => ({ key, label: `${label} (${count})` })),
                value: filter.key,
                onPick: (key) => show(key),
              },
            ]}
          />
        </div>
        <ErrorText>{action.error ?? error}</ErrorText>
        <StatusText>{result}</StatusText>
        {confident.length > 0 && (
          <label className="flex min-h-12 w-fit cursor-pointer items-center gap-4">
            <input
              type="checkbox"
              className={checkboxClass}
              checked={allTicked}
              onChange={() => setTicked(new Set(allTicked ? [] : confident.map(({ id }) => id)))}
            />
            <span>
              Select all
              {approvable.length > confident.length && (
                <span className="text-soft">
                  {" "}
                  (skips {approvable.length - confident.length} low confidence)
                </span>
              )}
            </span>
          </label>
        )}
        {shown.length > 0 ? (
          <ItemTable items={shown} ticked={approving ? ticked : undefined} onTick={toggle} />
        ) : (
          <p className="text-soft">Nothing here.</p>
        )}
      </div>
      {main && (
        <div className="sticky bottom-[calc(4rem+env(safe-area-inset-bottom))] z-2 bg-white px-8 py-2 md:bottom-0 md:col-span-2 md:px-0 md:py-4">
          <Button variant="main" className="md:w-72" disabled={action.busy} onClick={main.run}>
            {action.busy ? main.busy : main.label}
          </Button>
        </div>
      )}
    </>
  );
}

export default function BoxesPage() {
  return (
    <Suspense>
      <Dashboard />
    </Suspense>
  );
}
