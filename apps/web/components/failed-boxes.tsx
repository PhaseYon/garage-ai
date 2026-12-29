"use client";

import Link from "next/link";
import { saveBox, useBoxes } from "@/lib/boxes";
import { Button, ErrorText, linkClass } from "./ui";

export function FailedBoxes() {
  const failed = useBoxes().filter((box) => box.error);
  if (!failed.length) return null;
  return (
    <ul className="grid gap-4 px-8 pb-4 md:px-0 md:pt-4">
      {failed.map((box) => (
        <li key={box.item.id} className="flex items-center justify-between gap-4 md:justify-start md:gap-8">
          <ErrorText>
            <Link href={`/items/${box.item.id}`} className={linkClass}>
              {box.item.upc}
            </Link>{" "}
            photo not saved. {box.error}
          </ErrorText>
          <Button
            className="shrink-0"
            disabled={box.state === "saving"}
            onClick={() => saveBox(box)}
          >
            {box.state === "saving" ? "Saving…" : "Try again"}
          </Button>
        </li>
      ))}
    </ul>
  );
}
