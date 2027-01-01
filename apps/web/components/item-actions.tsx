"use client";

import Link from "next/link";
import { useAction } from "@/lib/hooks";
import {
  boxNames,
  boxPage,
  finishStep,
  isEditable,
  isResearching,
  needsOnlyPhoto,
} from "@/lib/items";
import { useMe } from "@/lib/me";
import { archiveItems, deleteItems, exportItems, isDoubleTap, moveItems } from "@/lib/moves";
import { attempt } from "@/lib/toasts";
import type { Item, Status } from "@/lib/types";
import type { IconName } from "./icon";
import { AddPhoto } from "./item-photos";
import { Button, buttonClass, Menu, menuItemClass, type Variant } from "./ui";

interface Step {
  label: string;
  href?: string;
  run?: (items: Item[]) => Promise<void>;
}

const MOVES: [Status, string][] = [
  ["ready", "Back to ready"],
  ["exported", "Back to exported"],
  ["listed", "Mark listed"],
  ["sold", "Mark sold"],
  ["shipped", "Mark shipped"],
  ["failed", "eBay rejected it"],
  ["ended", "Listing ended"],
];

const STEPS: Partial<Record<Status, Step>> = {
  ready: { label: "Export", run: exportItems },
  exported: { label: "Mark listed", run: (items) => moveItems(items, "listed") },
  listed: { label: "Mark sold", run: (items) => moveItems(items, "sold") },
  sold: { label: "Mark shipped", run: (items) => moveItems(items, "shipped") },
  failed: { label: "Export again", run: exportItems },
  ended: { label: "List again", run: exportItems },
};

const UNARCHIVE: Step = { label: "Unarchive", run: (items) => archiveItems(items, false) };

function nextStep(item: Item): Step | undefined {
  if (item.archived_at) return UNARCHIVE;
  if (isResearching(item)) return undefined;
  return item.status === "scanned" ? finishStep(item) : STEPS[item.status];
}

function canMove(item: Item, status: Status): boolean {
  if (item.archived_at || item.status === "scanned" || item.status === status) return false;
  if (status === "exported" || status === "failed") return !!item.export;
  if (status === "ended") return !!item.listed_at;
  return status !== "ready" || !item.missing.length;
}

export function NextStep({
  items,
  variant,
  className = "",
}: {
  items: Item[];
  variant?: Variant;
  className?: string;
}) {
  const { busy, run } = useAction();
  const { isOwner } = useMe();
  const [first, ...others] = items;
  const step = first && nextStep(first);
  if (!step || others.some((item) => nextStep(item)?.label !== step.label)) return null;

  const { href, run: work } = step;
  const isExport = work === exportItems;
  if (isExport && !isOwner) return null;
  if (!work) {
    if (!href || others.length) return null;
    return needsOnlyPhoto(first) ? (
      <AddPhoto item={first} variant={variant} className={className} />
    ) : (
      <Link href={href} className={`${buttonClass(variant)} ${className}`}>
        {step.label}
      </Link>
    );
  }
  const press = () => {
    if (!isDoubleTap()) void run(() => attempt(() => work(items)));
  };
  return (
    <Button variant={variant} className={className} disabled={busy} onClick={press}>
      {busy && isExport ? "Exporting…" : step.label}
      {others.length > 0 && ` (${items.length})`}
    </Button>
  );
}

export function ItemMenu({
  items,
  icon,
  className,
  onDelete,
}: {
  items: Item[];
  icon?: IconName;
  className?: string;
  onDelete?: () => void;
}) {
  const [first, ...others] = items;
  if (!first) return null;
  const next = nextStep(first)?.label;
  const moves = MOVES.filter(
    ([status, label]) => label !== next && items.every((item) => canMove(item, status)),
  );
  const isArchived = items.every(({ archived_at }) => archived_at);
  const remove = async () => {
    if (await deleteItems(items)) onDelete?.();
  };
  const choices: [string, () => Promise<void>][] = [
    ...moves.map(([status, label]): [string, () => Promise<void>] => [
      label,
      () => moveItems(items, status),
    ]),
    [isArchived ? "Unarchive" : "Archive", () => archiveItems(items, !isArchived)],
    ["Delete…", remove],
  ];
  return (
    <Menu
      label={`More for ${boxNames(items).toLowerCase()}`}
      title={boxNames(items)}
      icon={icon}
      className={className}
    >
      {!others.length && isEditable(first) && !first.archived_at && (
        <Link href={boxPage(first.id, "")} className={menuItemClass}>
          Edit
        </Link>
      )}
      {choices.map(([label, work]) => (
        <button
          key={label}
          type="button"
          className={menuItemClass}
          onClick={() => void attempt(work)}
        >
          {label}
        </button>
      ))}
    </Menu>
  );
}
