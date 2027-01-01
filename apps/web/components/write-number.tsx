"use client";

import { useEffect, useEffectEvent, useState } from "react";
import type { SavedBox } from "@/lib/boxes";
import { keepCamera } from "@/lib/camera";
import { DOUBLE_TAP_MS } from "@/lib/moves";
import { Icon } from "./icon";
import { ScanStep } from "./scan-step";
import { Button } from "./ui";

const CHECK_MS = 700;

export function WriteNumber({
  box: { number, state },
  onDone,
}: {
  box: SavedBox;
  onDone: () => void;
}) {
  const [shownAt] = useState(() => Date.now());
  const [isWritten, setIsWritten] = useState(false);
  const finish = useEffectEvent(onDone);

  useEffect(keepCamera, []);
  useEffect(() => {
    if (!isWritten) return;
    const timer = setTimeout(() => finish(), CHECK_MS);
    return () => clearTimeout(timer);
  }, [isWritten]);

  if (number === undefined) {
    const hasFailed = state === "failed";
    return (
      <ScanStep
        view={<Icon name="box" className="size-16 text-line" />}
        title={hasFailed ? "No number yet" : "Getting the number…"}
        hint={hasFailed ? "Try again above, or find it on Home once the box is sent." : undefined}
      >
        <Button variant="step" disabled>
          Done
        </Button>
        <Button variant="plain" onClick={onDone}>
          Write it later
        </Button>
      </ScanStep>
    );
  }

  return (
    <ScanStep
      view={
        isWritten ? (
          <span key="check" className="animate-pop rounded-full bg-accent p-6 text-white">
            <Icon name="check" className="size-20" />
          </span>
        ) : (
          <strong className="animate-pop text-[8rem]/none font-light tabular-nums">{number}</strong>
        )
      }
      title={isWritten ? `Marked with ${number}` : "Write this number on the box"}
      hint={isWritten ? undefined : "It’s how you’ll find the box when it sells."}
    >
      <Button
        variant="step"
        disabled={isWritten}
        onClick={() => {
          if (Date.now() - shownAt > DOUBLE_TAP_MS) setIsWritten(true);
        }}
      >
        Done
      </Button>
    </ScanStep>
  );
}
