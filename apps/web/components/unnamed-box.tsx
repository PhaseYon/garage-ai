"use client";

import Link from "next/link";
import { useBoxes } from "@/lib/boxes";
import { useApi } from "@/lib/hooks";
import { needsName } from "@/lib/items";
import type { Item } from "@/lib/types";
import { linkClass } from "./ui";

export function UnnamedBox() {
  const scanned = useBoxes().map((box) => box.item.id);
  const { data: items } = useApi<Item[]>("/items", { poll: true });
  const unnamed = items?.find((item) => scanned.includes(item.id) && needsName(item));
  if (!unnamed) return null;
  return (
    <p role="status" className="px-8 py-4 md:col-span-2 md:p-0">
      Couldn’t identify {unnamed.upc}.{" "}
      <Link href={`/items/${unnamed.id}`} className={linkClass}>
        What’s the product?
      </Link>
    </p>
  );
}
