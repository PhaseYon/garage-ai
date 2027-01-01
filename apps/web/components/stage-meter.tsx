import { needsAttention, STAGES, stagesDone, statusText } from "@/lib/items";
import type { Item } from "@/lib/types";
import { Icon } from "./icon";

export function StageMeter({ item, now }: { item: Item; now: number }) {
  const isUrgent = needsAttention(item, now);
  return (
    <div className="grid content-center gap-1.5">
      <span aria-hidden="true" className="flex gap-1">
        {STAGES.map((stage, index) => (
          <span
            key={stage}
            className={`h-1.5 w-full max-w-7 rounded-full ${index < stagesDone(item) ? "bg-accent" : "bg-ink/12"}`}
          />
        ))}
      </span>
      <span className={`flex gap-1.5 ${isUrgent ? "font-medium" : "text-soft"}`}>
        {isUrgent && <Icon name="alert" className="mt-0.5 size-5" />}
        <span className="line-clamp-2 wrap-anywhere">{statusText(item, now)}</span>
      </span>
    </div>
  );
}
