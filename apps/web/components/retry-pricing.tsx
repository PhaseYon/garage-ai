"use client";

import { money } from "@/lib/format";
import { useAction } from "@/lib/hooks";
import { CONDITION_LABELS, isEditable, isResearching, needsName, sizeText } from "@/lib/items";
import { retryPricing, swapRetry } from "@/lib/moves";
import { attempt } from "@/lib/toasts";
import type { FullItem } from "@/lib/types";
import { Icon } from "./icon";
import { Research } from "./item-research";
import { Button, cardClass, StatusText } from "./ui";

type Row = [name: string, before: string, after: string];

const answers = (item: FullItem): Record<string, string | null> => ({
  Title: item.title,
  Category: item.category?.split(" > ").at(-1) ?? null,
  Brand: item.brand,
  Type: item.item_type,
  ...item.specifics,
  Condition: CONDITION_LABELS[item.condition],
  "Weight and size": sizeText(item),
  Description: item.description,
});

function compare(before: FullItem, after: FullItem): Row[] {
  const [old, fresh] = [answers(before), answers(after)];
  return Object.keys({ ...old, ...fresh }).map((name) => [
    name,
    old[name] ?? "Blank",
    fresh[name] ?? "Blank",
  ]);
}

function Progress({ retry }: { retry: FullItem }) {
  const steps: [string, boolean][] = [
    ["Reading the label", !!retry.product_name],
    ["Writing the listing", !!retry.title],
    ["Finding the price", false],
  ];
  const current = steps.findIndex(([, isDone]) => !isDone);
  return (
    <ol aria-label="Retry progress" className="grid gap-3">
      {steps.map(([name, isDone], index) => (
        <li
          key={name}
          aria-current={index === current ? "step" : undefined}
          className={`flex items-center gap-3 ${index > current ? "text-soft" : ""}`}
        >
          <span
            className={`grid size-7 place-items-center rounded-full ${isDone ? "bg-accent text-white" : "bg-white"}`}
          >
            {isDone && <Icon name="check" className="size-4" />}
            {index === current && <span className="size-2.5 animate-pulse rounded-full bg-accent" />}
          </span>
          {name}
        </li>
      ))}
    </ol>
  );
}

function PriceCard({ name, item, isOn }: { name: string; item: FullItem; isOn: boolean }) {
  return (
    <div className={`min-w-0 rounded-2xl bg-white p-4 ${isOn ? "ring-2 ring-accent" : ""}`}>
      <p className={isOn ? "font-medium text-accent" : "text-soft"}>{name}</p>
      <p className="text-3xl/10 font-light tabular-nums">{item.price ? money(item.price) : "No price"}</p>
      {item.payout && <p className="text-soft">You’d make {money(item.payout)}</p>}
    </div>
  );
}

const isInUse = (item: FullItem, retry: FullItem) =>
  (item.price_runs.at(-1)?.id ?? "") > (retry.price_runs.at(-1)?.id ?? "");

function Comparison({ item, retry }: { item: FullItem; retry: FullItem }) {
  const isUsed = isInUse(item, retry);
  const [before, after] = isUsed ? [retry, item] : [item, retry];
  const rows = compare(before, after);
  const changed = rows.filter(([, old, fresh]) => old !== fresh);
  const same = rows.filter(([, old, fresh]) => old === fresh).map(([name]) => name);
  const run = after.price_runs.at(-1);
  return (
    <>
      <div className="grid grid-cols-2 gap-3">
        <PriceCard name={isUsed ? "Before" : "On this box"} item={before} isOn={!isUsed} />
        <PriceCard name={isUsed ? "On this box" : "Retry"} item={after} isOn={isUsed} />
      </div>
      {changed.length > 0 && (
        <dl className="grid gap-4">
          {changed.map(([name, old, fresh]) => (
            <div key={name} className="grid grid-cols-2 gap-x-6 border-t border-line/30 pt-3">
              <dt className="col-span-2 text-soft">{name}</dt>
              <dd className="line-clamp-6 text-soft wrap-anywhere">{old}</dd>
              <dd className="line-clamp-6 wrap-anywhere">{fresh}</dd>
            </div>
          ))}
        </dl>
      )}
      {same.length > 0 && <p className="text-soft">The same both times: {same.join(", ")}.</p>}
      {run && (
        <div className="grid gap-2 border-t border-line/30 pt-4">
          <h3>Why {after.market_price ? `a ${money(after.market_price)} market price` : "no price"}</h3>
          <Research run={run} />
        </div>
      )}
    </>
  );
}

export function RetryPricing({ item }: { item: FullItem }) {
  const { busy, run } = useAction();
  const { retry } = item;
  const isRunning = !!retry && isResearching(retry);
  const isPriced = !!retry && (!!retry.price_runs.length || !!retry.price);
  const canUse = retry?.price && !isRunning && isEditable(item) && !item.archived_at;
  if (isResearching(item) || (!item.labels.length && !item.product_name)) return null;

  const press = (work: () => Promise<void>) => () => void run(() => attempt(work));
  return (
    <section id="retry" className={`${cardClass} grid scroll-mt-4 grid-cols-1 gap-5`}>
      <div className="grid gap-1">
        <h2>Retry pricing</h2>
        <p className="text-soft">
          Claude starts over from {item.labels.length ? "the same label" : "the name you typed"}, and
          you compare the two answers.{" "}
          {isEditable(item)
            ? "This box stays as it is unless you use the new one."
            : "Your eBay listing stays as it is."}
        </p>
      </div>
      {isRunning && <Progress retry={retry} />}
      {retry && !isRunning && isPriced && <Comparison item={item} retry={retry} />}
      {retry && !isRunning && !isPriced && (
        <StatusText>
          {needsName(retry)
            ? "Claude couldn’t tell what it is from the label this time."
            : `That didn’t work. ${retry.research_error ?? ""}`}
        </StatusText>
      )}
      {!isRunning && (
        <div className="flex flex-wrap gap-3">
          {canUse && (
            <Button
              variant={isInUse(item, retry) ? "card" : "action"}
              disabled={busy}
              onClick={press(() => swapRetry(item))}
            >
              {isInUse(item, retry) ? "Switch back" : "Use the retry"}
            </Button>
          )}
          <Button variant="card" disabled={busy} onClick={press(() => retryPricing(item))}>
            {retry ? "Retry again" : "Retry pricing"}
          </Button>
        </div>
      )}
    </section>
  );
}
