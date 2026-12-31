import Link from "next/link";
import { isReady, itemName, money, researchFailed, researchNote, statusText } from "@/lib/items";
import type { Item } from "@/lib/types";
import { Thumbnail } from "./thumbnail";

export function ItemTable({ items }: { items: Item[] }) {
  return (
    <table className="w-full table-fixed border-collapse text-left">
      <thead className="text-soft">
        <tr className="border-b border-line *:pb-3 *:font-normal">
          <th>Name</th>
          <th className="w-24 text-right lg:w-28">Price</th>
          <th className="w-72 pl-10 max-lg:hidden">Category</th>
        </tr>
      </thead>
      <tbody>
        {items.map((item) => {
          const category = item.category?.split(" > ").at(-1);
          return (
            <tr
              key={item.id}
              className="relative border-b border-fill *:py-3 hover:bg-fill/50 has-focus-visible:bg-fill/50"
            >
              <td>
                <div className="flex items-center gap-4">
                  <Thumbnail item={item} />
                  <span className="min-w-0">
                    <Link
                      href={`/items/${item.id}`}
                      className="wrap-anywhere after:absolute after:inset-0"
                    >
                      {itemName(item)}
                    </Link>
                    <span className="block text-soft lg:hidden">{category}</span>
                    <span
                      className={`block ${researchFailed(item) ? "font-medium text-ink" : "text-soft"}`}
                    >
                      {isReady(item) ? researchNote(item) : statusText(item)}
                    </span>
                  </span>
                </div>
              </td>
              <td className="text-right tabular-nums">{item.price ? money(item.price) : "–"}</td>
              <td className="pl-10 max-lg:hidden">{category ?? "–"}</td>
            </tr>
          );
        })}
      </tbody>
    </table>
  );
}
