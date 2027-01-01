import { CONDITION_LABELS } from "@/lib/items";
import type { Item } from "@/lib/types";

export function ItemDetails({ item }: { item: Item }) {
  const details = [
    ["Category", item.category],
    ["Brand", item.brand],
    ["Type", item.item_type],
    ...Object.entries(item.specifics),
    ["Condition", CONDITION_LABELS[item.condition]],
    ["Description", item.description],
  ];
  return (
    <dl className="grid content-start gap-6 lg:col-start-2 lg:row-span-2">
      {details.map(([name, value]) => (
        <div key={name}>
          <dt className="font-semibold">{name}</dt>
          <dd className="whitespace-pre-line wrap-anywhere">{value || "–"}</dd>
        </div>
      ))}
    </dl>
  );
}
