import Link from "next/link";
import { money } from "@/lib/format";
import { boxPage, isResearching, isSold, itemName } from "@/lib/items";
import type { Item } from "@/lib/types";
import { ItemMenu, NextStep } from "./item-actions";
import { StageMeter } from "./stage-meter";
import { Thumbnail } from "./thumbnail";
import { checkboxClass } from "./ui";

export interface Picking {
  picked: ReadonlySet<string>;
  isPicking: boolean;
  toggle: (id: string) => void;
}

function Price({ item }: { item: Item }) {
  if (!item.price) return isResearching(item) ? "Pricing…" : "No price";
  return (
    <>
      <span className="tabular-nums md:block">{money(item.sold_price ?? item.price)}</span>{" "}
      {item.payout && (
        <span className="text-soft tabular-nums">
          {isSold(item) ? "Made" : "You’d make"} {money(item.payout)}
        </span>
      )}
    </>
  );
}

export function BoxRow({
  item,
  now,
  canEdit,
  picking: { picked, isPicking, toggle },
  onOpen,
}: {
  item: Item;
  now: number;
  canEdit: boolean;
  picking: Picking;
  onOpen: () => void;
}) {
  const isPicked = picked.has(item.id);
  const shelf = item.shelf && `Shelf ${item.shelf}`;
  return (
    <li
      className={`relative grid grid-cols-[auto_minmax(0,1fr)_auto_1.75rem] gap-x-4 py-4 before:absolute before:inset-x-0 before:bottom-0 before:border-b before:border-fill md:before:inset-x-4 max-md:-mx-5 max-md:px-5 max-md:[grid-template-areas:"photo_name_name_menu"_"photo_price_price_price"_"photo_status_step_step"] md:-mx-4 md:grid-cols-[auto_minmax(0,1fr)_8.5rem_8rem_8.5rem_2.5rem] md:items-center md:rounded-2xl md:px-4 md:py-3 md:[grid-template-areas:"photo_name_status_price_step_menu"] lg:grid-cols-[auto_minmax(0,1fr)_12rem_10rem_9rem_2.5rem] ${isPicked ? "bg-tint" : "hover:bg-fill/40"}`}
    >
      <div className="flex gap-3 [grid-area:photo] md:items-center">
        {canEdit && (
          <label
            className={`grid place-items-center self-center ${isPicking ? "after:absolute after:inset-0 after:z-10 after:cursor-pointer" : "relative z-10 -my-3 -ml-3 p-3 max-md:hidden"}`}
          >
            <input
              type="checkbox"
              aria-label={`Select box ${item.number}`}
              className={checkboxClass}
              checked={isPicked}
              onChange={() => toggle(item.id)}
            />
          </label>
        )}
        <div className="w-18">
          <Thumbnail item={item} />
          <span className="mt-1 line-clamp-2 text-center text-sm/5 text-soft wrap-anywhere md:hidden">
            {shelf}
          </span>
        </div>
      </div>
      <div className="min-w-0 [grid-area:name]">
        <Link
          href={boxPage(item.id)}
          className="line-clamp-2 wrap-anywhere after:absolute after:inset-0"
          onClick={onOpen}
        >
          {itemName(item)}
        </Link>
        <span className="line-clamp-1 text-soft max-md:hidden">
          {[shelf, item.category?.split(" > ").at(-1)].filter(Boolean).join(" · ")}
        </span>
      </div>
      <div className="[grid-area:price] md:text-right">
        <Price item={item} />
      </div>
      <div className="content-end self-stretch [grid-area:status] max-md:pt-2.5 md:self-center">
        <StageMeter item={item} now={now} />
      </div>
      {canEdit && !isPicking && !picked.size && (
        <>
          <div className="relative z-10 self-end justify-self-end [grid-area:step] empty:hidden max-md:pt-1.5 md:self-center">
            <NextStep items={[item]} />
          </div>
          <div className="relative z-10 -mt-3 -mr-3 justify-self-end [grid-area:menu] md:mt-0 md:-mr-2">
            <ItemMenu items={[item]} />
          </div>
        </>
      )}
    </li>
  );
}
