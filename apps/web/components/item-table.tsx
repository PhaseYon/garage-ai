import Link from "next/link";
import { isBatchApprovable, itemName, money, researchFailed, statusText, timeAgo } from "@/lib/items";
import type { Item } from "@/lib/types";
import { Thumbnail } from "./thumbnail";
import { checkboxClass } from "./ui";

const DESKTOP = "max-lg:hidden";

interface ItemTableProps {
  items: Item[];
  ticked?: ReadonlySet<string>;
  onTick: (id: string) => void;
}

export function ItemTable({ items, ticked, onTick }: ItemTableProps) {
  return (
    <table className="w-full table-fixed border-collapse text-left">
      <thead className="text-soft">
        <tr className="border-b border-line *:pb-3 *:font-normal">
          {ticked && (
            <th className="w-12">
              <span className="sr-only">Select</span>
            </th>
          )}
          <th>Name</th>
          <th className="w-20 text-right lg:w-28">Price</th>
          <th className={`w-32 text-right ${DESKTOP}`}>You’d make</th>
          <th className={`w-72 px-10 ${DESKTOP}`}>Status</th>
          <th className={`w-36 ${DESKTOP}`}>Added</th>
        </tr>
      </thead>
      <tbody>
        {items.map((item) => {
          const status = (
            <span className={researchFailed(item) ? "font-medium text-ink" : "text-soft"}>
              {statusText(item)}
            </span>
          );
          return (
            <tr
              key={item.id}
              className="relative border-b border-fill *:py-3 hover:bg-fill/50 has-focus-visible:bg-fill/50"
            >
              {ticked && (
                <td className="w-12">
                  {isBatchApprovable(item) && (
                    <label className="relative z-1 -my-3 -ml-3 flex size-12 cursor-pointer items-center justify-center">
                      <input
                        type="checkbox"
                        className={checkboxClass}
                        aria-label={`Select ${itemName(item)}`}
                        checked={ticked.has(item.id)}
                        onChange={() => onTick(item.id)}
                      />
                    </label>
                  )}
                </td>
              )}
              <td>
                <div className="flex items-center gap-4">
                  <Thumbnail item={item} />
                  <span className="min-w-0">
                    <Link
                      href={`/items/${item.id}`}
                      className="line-clamp-2 wrap-anywhere after:absolute after:inset-0 lg:line-clamp-1"
                    >
                      {itemName(item)}
                    </Link>
                    <span className="block lg:hidden">{status}</span>
                  </span>
                </div>
              </td>
              <td className="w-24 text-right tabular-nums md:w-28">
                {item.price ? money(item.price) : "–"}
              </td>
              <td className={`text-right tabular-nums ${DESKTOP}`}>
                {item.payout ? money(item.payout) : "–"}
              </td>
              <td className={`px-10 ${DESKTOP}`}>{status}</td>
              <td className={`text-soft ${DESKTOP}`}>{timeAgo(item.created_at)}</td>
            </tr>
          );
        })}
      </tbody>
    </table>
  );
}
