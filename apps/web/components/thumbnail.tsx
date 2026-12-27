import Image from "next/image";
import type { Item } from "@/lib/types";

export function Thumbnail({ item: { photos } }: { item: Item }) {
  return (
    <span className="size-14 shrink-0 overflow-hidden rounded-lg bg-fill">
      {photos[0] && (
        <Image
          src={`/api/photos/${photos[0].id}`}
          alt=""
          width={56}
          height={56}
          className="size-full object-cover"
        />
      )}
    </span>
  );
}
