import type { Item } from "@/lib/types";
import { ItemMenu, NextStep } from "./item-actions";
import { Button } from "./ui";
import { Icon } from "./icon";

export function PickBar({ items, onClear }: { items: Item[]; onClear: () => void }) {
  return (
    <div
      role="toolbar"
      aria-label="Selected boxes"
      className="fixed inset-x-0 bottom-0 z-30 flex items-center gap-2 bg-ink px-3 py-2 pb-[calc(0.5rem+env(safe-area-inset-bottom))] text-white md:inset-x-auto md:bottom-6 md:left-1/2 md:-translate-x-1/2 md:rounded-full md:pb-2 md:shadow-[0_0.5rem_2rem_#00000033]"
    >
      <Button
        variant="icon"
        aria-label="Stop selecting"
        className="hover:bg-white/15!"
        onClick={onClear}
      >
        <Icon name="close" />
      </Button>
      <span className="mr-auto whitespace-nowrap tabular-nums md:mr-6">{items.length} selected</span>
      <NextStep items={items} variant="card" className="text-ink" />
      <ItemMenu items={items} className="hover:bg-white/15!" onDelete={onClear} />
    </div>
  );
}
