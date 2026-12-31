"use client";

import { useSearchParams } from "next/navigation";
import { Suspense } from "react";
import { FilterMenu } from "@/components/filter-menu";
import { ItemTable } from "@/components/item-table";
import { Button, ErrorText, Message, StatusText } from "@/components/ui";
import { api } from "@/lib/api";
import { saveExport, writableFolder } from "@/lib/exports";
import { useAction, useApi } from "@/lib/hooks";
import { ALL, FILTERS, isReady, isSold, isUnsold, NEWEST, payoutTotal, plural, SORTS } from "@/lib/items";
import type { Export, Item } from "@/lib/types";

function Dashboard() {
  const params = useSearchParams();
  const { data: items, error, reload } = useApi<Item[]>("/items", { poll: true });
  const action = useAction();
  const retrying = useAction();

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

  const show = (key: string, by: string = sort.key) =>
    window.history.replaceState(null, "", `/boxes?show=${key}&sort=${by}`);

  const shown = items.filter(filter.matches).sort(sort.compare);
  const ready = items.filter(isReady).length;
  const sold = items.filter(isSold);

  const exportItems = () =>
    action.run(async () => {
      const folder = await writableFolder();
      const created = await api<Export>("/exports", "POST");
      void reload();
      await saveExport(created, folder);
    });

  const filterLabel = [
    filter !== ALL && `${filter.label} (${shown.length})`,
    sort !== NEWEST && sort.label,
  ]
    .filter(Boolean)
    .join(" · ");

  return (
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
        <div className="flex flex-wrap gap-4">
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
          <Button variant="action" disabled={action.busy || !ready} onClick={exportItems}>
            {action.busy ? "Making file…" : ready ? `Export ${plural(ready, "item")}` : "Nothing to export"}
          </Button>
        </div>
      </div>
      <ErrorText>{action.error ?? error}</ErrorText>
      {shown.length > 0 ? (
        <ItemTable items={shown} />
      ) : (
        <p className="text-soft">Nothing here.</p>
      )}
    </div>
  );
}

export default function BoxesPage() {
  return (
    <Suspense>
      <Dashboard />
    </Suspense>
  );
}
