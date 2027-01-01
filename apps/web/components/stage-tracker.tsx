import { showDay } from "@/lib/format";
import { STAGES, stagesDone } from "@/lib/items";
import type { Item } from "@/lib/types";

const NAMES = {
  ready: "Ready",
  exported: "Exported",
  listed: "Listed",
  sold: "Sold",
  shipped: "Shipped",
};

export function StageTracker({ item }: { item: Item }) {
  const done = stagesDone(item);
  const dates = {
    ready: null,
    exported: item.export?.created_at,
    listed: item.listed_at,
    sold: item.sold_at,
    shipped: item.shipped_at,
  };
  return (
    <ol aria-label="Stages" className="grid max-w-3xl grid-cols-5 gap-1.5 md:gap-3">
      {STAGES.map((stage, index) => {
        const date = index < done && dates[stage];
        return (
          <li key={stage} aria-current={index === done - 1 ? "step" : undefined} className="group">
            <span
              aria-hidden="true"
              className={`mb-2 block h-1.5 rounded-full ${index < done ? "bg-accent" : "bg-ink/12"}`}
            />
            <span
              className={`block text-sm/5 group-aria-[current]:font-semibold md:text-base ${index < done ? "" : "text-soft"}`}
            >
              {NAMES[stage]}
              {index < done && <span className="sr-only">, done</span>}
            </span>
            {date && <span className="block text-sm/5 text-soft">{showDay(date).split(", ")[1]}</span>}
          </li>
        );
      })}
    </ol>
  );
}
