"use client";

import { useState } from "react";
import { api } from "@/lib/api";
import { useAction } from "@/lib/hooks";
import { isEditable, money, researchFailed, researchNote } from "@/lib/items";
import type { Comparable, Item } from "@/lib/types";
import { Button, checkboxClass, ErrorText, Field, inputClass, OutsideLink, StatusText } from "./ui";

const MAX_RUNS = 4;

const summaryClass = "flex min-h-12 cursor-pointer items-center underline underline-offset-4";

const isWebLink = (url: string) => /^https?:\/\//i.test(url);

function Comparables({ comparables }: { comparables: Comparable[] }) {
  return (
    <ul className="grid gap-6">
      {comparables.map(({ title, url, source, total_price, used, reason }, index) => (
        <li key={index} className="flex justify-between gap-4">
          <span className="min-w-0 wrap-anywhere">
            {isWebLink(url) ? <OutsideLink href={url}>{title}</OutsideLink> : title}
            <span className="block text-soft">
              {source}
              {reason && `: ${reason}`}
            </span>
          </span>
          <span className="shrink-0 text-right tabular-nums">
            {money(total_price)}
            <span className="block text-soft">{used ? "Counted" : "Not counted"}</span>
          </span>
        </li>
      ))}
    </ul>
  );
}

export function ItemResearch({ item, onChange }: { item: Item; onChange: (item: Item) => void }) {
  const { busy, error, run } = useAction();
  const [hint, setHint] = useState("");
  const [clearDetails, setClearDetails] = useState(false);
  const canRun = item.photos.length > 0 && item.price_runs.length < MAX_RUNS;
  const [latest, ...earlier] = item.price_runs.toReversed();
  const comparables = latest?.comparables ?? [];

  const retry = () =>
    run(async () => {
      if (clearDetails) {
        const cleared = { title: null, description: null, category_id: null };
        onChange(await api<Item>(`/items/${item.id}`, "PATCH", cleared));
      }
      const body = { hint: hint.trim() || null };
      onChange(await api<Item>(`/items/${item.id}/research`, "POST", body));
      setHint("");
      setClearDetails(false);
    });

  return (
    <section className="grid gap-4">
      <h2>Price research</h2>
      <StatusText>{researchNote(item)}</StatusText>
      {researchFailed(item) && (
        <p>
          {canRun ? "Run it again, or set" : "Set"} your own price at the top and fill in the listing.
          {latest && " These are the listings from the last run that worked."}
        </p>
      )}
      {comparables.length > 0 && <Comparables comparables={comparables} />}
      {earlier.length > 0 && (
        <details>
          <summary className={summaryClass}>Earlier research ({earlier.length})</summary>
          <ul className="grid gap-8 pt-2">
            {earlier.map(({ id, market_price, hint: usedHint, comparables: listings }) => (
              <li key={id} className="grid gap-4">
                <p>
                  {market_price ? `Market price ${money(market_price)}` : "No price found"}
                  {usedHint && <span className="text-soft"> with the hint “{usedHint}”</span>}
                </p>
                <Comparables comparables={listings} />
              </li>
            ))}
          </ul>
        </details>
      )}
      {isEditable(item) && !canRun && (
        <p className="text-soft">
          {item.photos.length ? `All ${MAX_RUNS} runs are used.` : "Add a photo to start."}
        </p>
      )}
      {isEditable(item) && canRun && (
        <details open={researchFailed(item)}>
          <summary className={summaryClass}>
            Wrong price or product? Try again
          </summary>
          <form
            className="grid gap-6 pt-2"
            onSubmit={(event) => {
              event.preventDefault();
              void retry();
            }}
          >
            <Field label="Hint (optional)">
              <input
                className={inputClass}
                maxLength={500}
                placeholder="For example: 2019 edition, 500 pieces"
                value={hint}
                onChange={(event) => setHint(event.target.value)}
              />
            </Field>
            <label className="flex min-h-12 cursor-pointer items-center gap-4">
              <input
                type="checkbox"
                className={checkboxClass}
                checked={clearDetails}
                onChange={(event) => setClearDetails(event.target.checked)}
              />
              Wrong product? Clear the title, description and category too
            </label>
            <Button type="submit" disabled={busy || item.research_state === "running"}>
              {busy ? "Starting…" : "Research again"}
            </Button>
            <ErrorText>{error}</ErrorText>
          </form>
        </details>
      )}
    </section>
  );
}
