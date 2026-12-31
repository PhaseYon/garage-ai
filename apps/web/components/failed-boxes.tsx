"use client";

import { saveBox, useBoxes } from "@/lib/boxes";
import { Button, ErrorText } from "./ui";

export function FailedBoxes() {
  const failed = useBoxes().filter(({ state }) => state === "failed");
  if (!failed.length) return null;
  return (
    <ul className="grid gap-4 px-8 pb-4 md:px-0 md:pt-4">
      {failed.map(({ key, itemId, error }) => (
        <li key={key} className="flex items-center justify-between gap-4 md:justify-start md:gap-8">
          <ErrorText>{itemId ? "Photo" : "Box"} not saved. {error}</ErrorText>
          <Button className="shrink-0" onClick={() => saveBox(key)}>
            Try again
          </Button>
        </li>
      ))}
    </ul>
  );
}
