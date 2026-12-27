"use client";

import { useState } from "react";
import { api } from "@/lib/api";
import { useAction } from "@/lib/hooks";
import { canNameProduct, isEditable, isResearching, money, researchFailed, researchNote } from "@/lib/items";
import type { Comparable, Item, PriceRun } from "@/lib/types";
import { Button, checkboxClass, ErrorText, Field, inputClass, OutsideLink, StatusText } from "./ui";

const MAX_RUNS = 4;

const summaryClass = "flex min-h-12 cursor-pointer items-center underline underline-offset-4";

const isWebLink = (url: string) => /^https?:\/\//i.test(url);

const SOLD_DATE = new Intl.DateTimeFormat("en", { dateStyle: "medium", timeZone: "UTC" });

const details = ({ source, sold_on, condition, reason }: Comparable) =>
  [
    source,
    sold_on && `Sold ${SOLD_DATE.format(Date.parse(sold_on))}`,
    condition?.replaceAll("_", " "),
    reason,
  ]
    .filter(Boolean)
    .join(" · ");

function ComparableRow({ comparable }: { comparable: Comparable }) {
  const { title, url, total_price, used } = comparable;
  return (
    <li className="flex justify-between gap-4">
      <span className="min-w-0 wrap-anywhere">
        {isWebLink(url) ? <OutsideLink href={url}>{title}</OutsideLink> : title}
        <span className="block text-soft">{details(comparable)}</span>
      </span>
      <span className="shrink-0 text-right tabular-nums">
        {money(total_price)}
        <span className="block text-soft">{used ? "Counted" : "Not counted"}</span>
      </span>
    </li>
  );
}

function Research({ run: { reasoning, comparables } }: { run: PriceRun }) {
  const counted = comparables.filter(({ used }) => used);
  const skipped = comparables.filter(({ used }) => !used);
  return (
    <>
      {reasoning && <p className="wrap-anywhere">{reasoning}</p>}
      {comparables.length > 0 && (
        <details>
          <summary className={summaryClass}>
            Listings behind the price ({counted.length} counted, {skipped.length} not)
          </summary>
          <ul className="grid gap-6 pt-2">
            {[...counted, ...skipped].map((comparable, index) => (
              <ComparableRow key={index} comparable={comparable} />
            ))}
          </ul>
        </details>
      )}
    </>
  );
}

export function ItemResearch({ item, onChange }: { item: Item; onChange: (item: Item) => void }) {
  const { busy, error, run } = useAction();
  const [hint, setHint] = useState("");
  const [clearDetails, setClearDetails] = useState(false);
  const runs = item.price_runs ?? [];
  const canRun = item.photos.length > 0 && runs.length < MAX_RUNS;
  const [latest, ...earlier] = runs.toReversed();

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
          {latest && " This is from the last run that worked."}
        </p>
      )}
      {latest && <Research run={latest} />}
      {earlier.length > 0 && (
        <details>
          <summary className={summaryClass}>Earlier research ({earlier.length})</summary>
          <ul className="grid gap-8 pt-2">
            {earlier.map((past) => (
              <li key={past.id} className="grid gap-4">
                <p>
                  {past.market_price ? `Market price ${money(past.market_price)}` : "No price found"}
                  {past.hint && <span className="text-soft"> with the hint “{past.hint}”</span>}
                </p>
                <Research run={past} />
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
      {isEditable(item) && canRun && !canNameProduct(item) && (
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
            <Button type="submit" disabled={busy || isResearching(item)}>
              {busy ? "Starting…" : "Research again"}
            </Button>
            <ErrorText>{error}</ErrorText>
          </form>
        </details>
      )}
    </section>
  );
}
