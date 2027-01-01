import Image from "next/image";
import type { Item } from "@/lib/types";
import { Icon } from "./icon";

export function Thumbnail({ item, className = "size-18" }: { item: Item; className?: string }) {
  const [photo] = item.photos;
  return (
    <span className={`relative block shrink-0 overflow-hidden rounded-xl bg-fill ${className}`}>
      {photo ? (
        <Image src={photo.url} alt="" width={96} height={96} className="size-full object-cover" />
      ) : (
        <span className="grid size-full place-items-center text-line">
          <Icon name="box" />
        </span>
      )}
      <span className="absolute bottom-0 left-0 min-w-6 rounded-tr-lg bg-ink px-1.5 text-center text-sm/5 font-medium text-white tabular-nums">
        <span className="sr-only">Box </span>
        {item.number}
      </span>
    </span>
  );
}
