"use client";

import Link from "next/link";
import { useApi } from "@/lib/cache";
import { dollars, money, plural } from "@/lib/format";
import { useCountUp, useNow } from "@/lib/hooks";
import { boxPage, itemName, statusText } from "@/lib/items";
import { madeCents } from "@/lib/money";
import { ITEMS } from "@/lib/moves";
import type { Item } from "@/lib/types";
import { Icon } from "./icon";
import { Thumbnail } from "./thumbnail";
import { Popup } from "./ui";

export function ScannedToday() {
  const { data: items } = useApi<Item[]>(ITEMS);
  const now = useNow();
  const midnight = new Date(now).setHours(0, 0, 0, 0);
  const today =
    items?.filter((item) => !item.archived_at && Date.parse(item.created_at) >= midnight) ?? [];
  const worth = useCountUp(madeCents(today) / 100);
  if (!today.length) return null;
  return (
    <Popup
      label={`${plural(today.length, "box")} scanned today`}
      title={`${plural(today.length, "box")} scanned today, worth about ${dollars(worth)} to you`}
      trigger={
        <>
          <span className="tabular-nums">
            {today.length} today{worth >= 1 && ` · ${dollars(worth)}`}
          </span>
          <Icon name="down" className="size-4" />
        </>
      }
      variant="pill"
    >
      <ul className="grid">
        {today.map((item) => (
          <li key={item.id}>
            <Link
              href={boxPage(item.id)}
              className="flex items-center gap-4 rounded-2xl p-3 hover:bg-fill"
            >
              <Thumbnail item={item} className="size-14" />
              <span className="min-w-0 flex-1">
                <span className="line-clamp-1 wrap-anywhere">{itemName(item)}</span>
                <span className="line-clamp-1 text-soft">{statusText(item, now)}</span>
              </span>
              {item.price && <span className="tabular-nums">{money(item.price)}</span>}
            </Link>
          </li>
        ))}
      </ul>
    </Popup>
  );
}
