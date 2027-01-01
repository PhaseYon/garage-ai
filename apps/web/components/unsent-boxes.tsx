"use client";

import { useEffect } from "react";
import { discardBox, restoreBoxes, retryBoxes, useBoxes } from "@/lib/boxes";
import { plural } from "@/lib/format";
import { ask } from "@/lib/questions";
import { attempt } from "@/lib/toasts";
import { Button } from "./ui";

export function UnsentBoxes() {
  const failed = useBoxes().filter(({ state }) => state === "failed");

  useEffect(() => {
    restoreBoxes().catch(() => undefined);
    window.addEventListener("online", retryBoxes);
    return () => window.removeEventListener("online", retryBoxes);
  }, []);

  const [first] = failed;
  if (!first) return null;
  const isPhotoOnly = failed.every(({ number }) => number !== undefined);
  const what = plural(failed.length, isPhotoOnly ? "photo" : "box");

  const discard = async () => {
    const sure = await ask({
      title: `Throw away ${what}?`,
      text: "It’s only saved on this device so far, so it can’t be brought back.",
      yes: "Throw away",
    });
    if (sure) await Promise.all(failed.map(({ id }) => discardBox(id)));
  };

  return (
    <div
      role="alert"
      className="mx-5 mt-3 flex flex-wrap items-center gap-x-4 gap-y-2 rounded-3xl bg-fill p-4 pl-5 md:mx-0"
    >
      <p className="min-w-52 flex-1">
        <strong className="font-semibold">{what} not sent yet.</strong> Saved on this device.{" "}
        <span className="text-soft">{first.error}</span>
      </p>
      <Button variant="card" onClick={retryBoxes}>
        Try again
      </Button>
      <Button variant="plain" onClick={() => void attempt(discard)}>
        Throw away
      </Button>
    </div>
  );
}
