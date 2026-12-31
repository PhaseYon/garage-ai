import { money, researchFailed, researchNote } from "@/lib/items";
import type { Comparable, Item, PriceRun } from "@/lib/types";
import { OutsideLink, StatusText } from "./ui";

const summaryClass = "flex min-h-12 cursor-pointer items-center underline underline-offset-4";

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
        <OutsideLink href={url}>{title}</OutsideLink>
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

export function ItemResearch({ item }: { item: Item }) {
  const latest = item.price_runs?.at(-1);
  return (
    <section className="grid content-start gap-4">
      <h2>Price research</h2>
      <StatusText>{researchNote(item)}</StatusText>
      {researchFailed(item) && <p>Press Edit to set the price and fill in the listing yourself.</p>}
      {latest && <Research run={latest} />}
    </section>
  );
}
