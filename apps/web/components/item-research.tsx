"use client";

import { useState } from "react";
import { api } from "@/lib/api";
import { useAction } from "@/lib/hooks";
import { isEditable, money, researchFailed } from "@/lib/items";
import type { Comparable, Item } from "@/lib/types";
import { ResearchNote } from "./item-summary";
import { Button, Card, ErrorText, Field, inputClass, OutsideLink } from "./ui";

const MAX_RUNS = 4;

const isWebLink = (url: string) => /^https?:\/\//i.test(url);

function Comparables({ comparables }: { comparables: Comparable[] }) {
  return (
    <table className="w-full table-fixed text-left text-sm">
      <thead className="border-b border-line text-muted">
        <tr>
          <th className="py-2 font-medium">Listing</th>
          <th className="w-20 py-2 text-right font-medium">Price</th>
          <th className="w-20 py-2 text-right font-medium">Counted</th>
        </tr>
      </thead>
      <tbody className="divide-y divide-line">
        {comparables.map(({ title, url, source, total_price, used, reason }, index) => (
          <tr key={index} className="align-top">
            <td className="break-words py-2 pr-2">
              {isWebLink(url) ? <OutsideLink href={url}>{title}</OutsideLink> : title}
              <span className="block text-muted">
                {source}
                {reason && `: ${reason}`}
              </span>
            </td>
            <td className="py-2 text-right tabular-nums">{money(total_price)}</td>
            <td className="py-2 text-right">{used ? "Yes" : "No"}</td>
          </tr>
        ))}
      </tbody>
    </table>
  );
}

export function ItemResearch({ item, onChange }: { item: Item; onChange: (item: Item) => void }) {
  const { busy, error, run } = useAction();
  const [hint, setHint] = useState("");
  const [clearDetails, setClearDetails] = useState(false);
  const canRun = item.photos.length > 0 && item.price_runs.length < MAX_RUNS;
  const comparables = item.price_runs.at(-1)?.comparables ?? [];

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
    <Card title="Price research">
      <p className="empty:hidden">
        <ResearchNote item={item} />
      </p>
      {researchFailed(item) && (
        <p>{canRun ? "Run it again, or fill in the listing yourself." : "Fill in the listing yourself."}</p>
      )}
      {comparables.length > 0 && <Comparables comparables={comparables} />}
      {isEditable(item) && !canRun && (
        <p className="text-muted">
          {item.photos.length ? `All ${MAX_RUNS} runs are used.` : "Add a photo to start."}
        </p>
      )}
      {isEditable(item) && canRun && (
        <details open={researchFailed(item)}>
          <summary className="flex min-h-11 cursor-pointer items-center font-semibold text-accent">
            Wrong price or product? Try again
          </summary>
          <form
            className="grid gap-3 pt-2"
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
            <label className="flex min-h-11 items-center gap-3">
              <input
                type="checkbox"
                className="size-5 shrink-0 accent-accent"
                checked={clearDetails}
                onChange={(event) => setClearDetails(event.target.checked)}
              />
              Wrong product? Clear the title, description and category too
            </label>
            <Button type="submit" disabled={busy || item.research_state === "running"}>
              Research again
            </Button>
            <ErrorText>{error}</ErrorText>
          </form>
        </details>
      )}
    </Card>
  );
}
