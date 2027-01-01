"use client";

import { useSearchParams } from "next/navigation";
import { Suspense, useEffect, useRef, useState } from "react";
import { BoxList } from "@/components/box-list";
import { FirstRun } from "@/components/first-run";
import { GarageMenu } from "@/components/garage-menu";
import { Icon } from "@/components/icon";
import { NextUp } from "@/components/next-up-cards";
import { PickBar } from "@/components/pick-bar";
import { Totals } from "@/components/totals";
import {
  Button,
  checkboxClass,
  LoadingRows,
  Message,
  PillSelect,
  Skeleton,
  tabClass,
} from "@/components/ui";
import { reload, useApi } from "@/lib/cache";
import { useAction, useIsPhone, useNow } from "@/lib/hooks";
import { hasNumber, matchesSearch, type SortKey, SORTS, TABS } from "@/lib/items";
import { useMe } from "@/lib/me";
import { ITEMS } from "@/lib/moves";
import type { Item } from "@/lib/types";

const ALWAYS_SHOWN = ["all", "ready", "listed", "sold", "shipped"];

function makeRoomForKeyboard(section: HTMLElement | null) {
  if (!section) return;
  section.style.minHeight = "100dvh";
  section.scrollIntoView();
}

function useSearchKey() {
  const input = useRef<HTMLInputElement>(null);
  useEffect(() => {
    const focus = (event: KeyboardEvent) => {
      const isTyping = (event.target as HTMLElement).closest("input, textarea, select, dialog");
      if (event.key !== "/" || isTyping) return;
      event.preventDefault();
      input.current?.focus();
    };
    document.addEventListener("keydown", focus);
    return () => document.removeEventListener("keydown", focus);
  }, []);
  return input;
}

function Boxes({ items, now, canEdit }: { items: Item[]; now: number; canEdit: boolean }) {
  const params = useSearchParams();
  const [search, setSearch] = useState(params.get("q") ?? "");
  const [picks, setPicks] = useState<ReadonlySet<string>>(new Set());
  const [isPicking, setIsPicking] = useState(false);
  const searchInput = useSearchKey();
  const isPhone = useIsPhone();

  const [allTab] = TABS;
  const tab = TABS.find(({ key }) => key === params.get("show")) ?? allTab;
  if (!tab) return null;
  const sortKey = params.get("sort") as SortKey | null;
  const sort: SortKey = sortKey && sortKey in SORTS ? sortKey : tab.sort;

  const go = (changes: Record<string, string | null>) => {
    const next = new URLSearchParams(params);
    for (const [name, value] of Object.entries(changes)) {
      if (value) next.set(name, value);
      else next.delete(name);
    }
    window.history.replaceState(null, "", `/boxes?${next}`);
  };
  const clearSearch = () => {
    setSearch("");
    go({ q: null });
  };

  const text = search.trim();
  const found = text ? items.filter((item) => matchesSearch(item, text)) : items;
  const sorted = found.filter(tab.matches).sort(SORTS[sort].compare);
  const numbered = sorted.find((item) => hasNumber(item, text));
  const shown = numbered ? [numbered, ...sorted.filter((item) => item !== numbered)] : sorted;
  const all = new Set(shown.map(({ id }) => id));
  const picked = all.intersection(picks);
  const pickedItems = shown.filter(({ id }) => picked.has(id));
  const isAllPicked = picked.size === all.size;

  const stopPicking = () => {
    setPicks(new Set());
    setIsPicking(false);
  };
  const toggle = (id: string) => setPicks(picks.symmetricDifference(new Set([id])));
  const toggleAll = () => setPicks(isAllPicked ? picks.difference(all) : picks.union(all));

  return (
    <section id="boxes" aria-label="Boxes" className="grid scroll-mt-4 grid-cols-1 gap-3">
      <div className="flex min-h-12 items-center justify-between">
        <h2>Boxes</h2>
        {canEdit && shown.length > 0 && (
          <Button
            variant="plain"
            className="-mr-2 md:hidden"
            onClick={isPicking ? stopPicking : () => setIsPicking(true)}
          >
            {isPicking ? "Done" : "Select"}
          </Button>
        )}
      </div>
      <div className="flex items-center justify-between gap-3">
        <div className="flex min-w-0 flex-1 items-center rounded-full bg-fill pr-1 has-[input:focus]:outline-3 has-[input:focus]:outline-ink md:max-w-sm">
          <label className="flex min-h-12 min-w-0 flex-1 items-center gap-3 pl-4">
            <Icon name="search" className="size-5 text-soft" />
            <input
              ref={searchInput}
              type="search"
              aria-label="Search boxes"
              placeholder="Search"
              className="min-w-0 flex-1 bg-transparent outline-none! placeholder:text-soft [&::-webkit-search-cancel-button]:appearance-none"
              value={search}
              onFocus={({ target }) => isPhone && makeRoomForKeyboard(target.closest("section"))}
              onChange={({ target }) => {
                setSearch(target.value);
                go({ q: target.value.trim() });
              }}
              onKeyDown={({ key, currentTarget }) => {
                if (key === "Enter") currentTarget.blur();
                if (key === "Escape") clearSearch();
              }}
            />
          </label>
          {search && (
            <Button
              variant="icon"
              aria-label="Clear the search"
              className="size-10! text-soft hover:text-ink"
              onClick={() => {
                clearSearch();
                if (!isPhone) searchInput.current?.focus();
              }}
            >
              <Icon name="close" className="size-5" />
            </Button>
          )}
        </div>
        <PillSelect
          aria-label="Sort by"
          value={sort}
          onChange={({ target }) => go({ sort: target.value })}
        >
          {Object.entries(SORTS).map(([key, { label }]) => (
            <option key={key} value={key}>
              {label}
            </option>
          ))}
        </PillSelect>
      </div>

      <nav
        aria-label="Stages"
        className="hide-scrollbar -mx-5 flex gap-1 overflow-x-auto px-5 md:mx-0 md:flex-wrap md:px-0"
      >
        {TABS.map(({ key, label, matches }) => ({ key, label, count: found.filter(matches).length }))
          .filter(({ key, count }) => count > 0 || ALWAYS_SHOWN.includes(key) || key === tab.key)
          .map(({ key, label, count }) => (
            <button
              key={key}
              type="button"
              aria-current={key === tab.key ? "true" : undefined}
              className={tabClass}
              onClick={() => {
                go({ show: key === "all" ? null : key, sort: null });
                setPicks(new Set());
              }}
            >
              {label} <span className="tabular-nums">{count}</span>
            </button>
          ))}
      </nav>

      {canEdit && shown.length > 0 && (
        <label
          className={`flex min-h-12 w-fit cursor-pointer items-center gap-3 text-soft ${isPicking ? "" : "max-md:hidden"}`}
        >
          <input
            type="checkbox"
            className={checkboxClass}
            checked={isAllPicked}
            onChange={toggleAll}
          />
          Select all {shown.length}
        </label>
      )}

      {shown.length > 0 ? (
        <BoxList
          key={`${tab.key} ${sort} ${search}`}
          view={`${tab.key} ${sort} ${search}`}
          items={shown}
          now={now}
          canEdit={canEdit}
          picking={{ picked, isPicking, toggle }}
        />
      ) : (
        <p className="py-8 text-soft">
          {text ? `Nothing matches “${text}” here.` : "No boxes at this stage."}
        </p>
      )}
      {pickedItems.length > 0 && <PickBar items={pickedItems} onClear={stopPicking} />}
    </section>
  );
}

function Home() {
  const { data: items, error } = useApi<Item[]>(ITEMS);
  const { canEdit } = useMe();
  const now = useNow();
  const retrying = useAction();

  if (!items && error) {
    return (
      <Message title="Can’t load your boxes">
        <p className="text-soft">Nothing is lost. {error}</p>
        <Button
          variant="action"
          disabled={retrying.busy}
          onClick={() => retrying.run(() => reload(ITEMS))}
        >
          {retrying.busy ? "Trying…" : "Try again"}
        </Button>
      </Message>
    );
  }

  return (
    <div className="grid grid-cols-1 content-start gap-10 px-5 pb-10 md:px-0 md:pt-8 md:pb-24">
      <h1 className="sr-only">Home</h1>
      <div className="-mb-8 pt-2 md:hidden">
        <GarageMenu />
      </div>
      {!items ? (
        <>
          <Skeleton className="h-28" />
          <LoadingRows />
        </>
      ) : items.length === 0 ? (
        <FirstRun canEdit={canEdit} />
      ) : (
        <>
          <Totals items={items} now={now} />
          {canEdit && <NextUp items={items} now={now} />}
          <Boxes items={items} now={now} canEdit={canEdit} />
        </>
      )}
    </div>
  );
}

export default function HomePage() {
  return (
    <Suspense>
      <Home />
    </Suspense>
  );
}
