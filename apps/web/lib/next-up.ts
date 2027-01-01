import { dollars, plural, showMoment } from "./format";
import {
  boxNames,
  boxPage,
  finishStep,
  isUnfinished,
  itemName,
  missingText,
  needsName,
  researchFailed,
  shipByText,
  SORTS,
} from "./items";
import { madeCents } from "./money";
import { exportItems, moveItems } from "./moves";
import type { Item } from "./types";

export interface Card {
  key: string;
  title: string;
  detail: string;
  href: string;
  button: string;
  isForOwner?: boolean;
  run?: () => Promise<void>;
}

const openBoxes = (items: Item[], tab: string) =>
  items.length === 1 && items[0] ? boxPage(items[0].id) : `/boxes?show=${tab}#boxes`;

export function nextUp(items: Item[], now: number): Card[] {
  const having = (matches: (item: Item) => boolean) =>
    items.filter((item) => !item.archived_at && matches(item));
  const isLive = ({ export: file }: Item) => !!file?.starts_at && Date.parse(file.starts_at) <= now;

  const sold = having(({ status }) => status === "sold").sort(SORTS.due.compare);
  const exported = having(({ status }) => status === "exported");
  const live = exported.filter(isLive);
  const waiting = exported.filter((item) => !isLive(item));
  const rejected = having(({ status }) => status === "failed");
  const unnamed = having(needsName);
  const unfinished = having((item) => isUnfinished(item) && !needsName(item));
  const ready = having(({ status }) => status === "ready");

  const [toShip] = sold;
  const [toFinish] = unfinished;
  const goesLive = waiting[0]?.export?.starts_at;
  const them = (boxes: Item[]) => (boxes.length === 1 ? "it" : "them");

  const cards: (Card | undefined)[] = [
    toShip && {
      key: "ship",
      title: `Ship ${boxNames(sold).toLowerCase()}`,
      detail:
        sold.length === 1
          ? [shipByText(toShip, now), toShip.shelf && `Shelf ${toShip.shelf}`].filter(Boolean).join(". ")
          : `Box ${toShip.number} first. ${shipByText(toShip, now)}`,
      href: openBoxes(sold, "sold"),
      button: sold.length === 1 ? "Mark shipped" : "See them",
      run: sold.length === 1 ? () => moveItems(sold, "shipped") : undefined,
    },
    live[0] && {
      key: "live",
      title: `${boxNames(live)} should be live`,
      detail: `Check eBay, then mark ${them(live)} here`,
      href: "/exports",
      button: "Mark listed",
      run: () => moveItems(live, "listed"),
    },
    rejected[0] && {
      key: "rejected",
      title: `Fix ${boxNames(rejected).toLowerCase()}`,
      detail: `eBay rejected ${them(rejected)}`,
      href: openBoxes(rejected, "failed"),
      button: rejected.length === 1 ? "Fix it" : "See them",
    },
    unnamed[0] && {
      key: "unnamed",
      title: `Name ${boxNames(unnamed).toLowerCase()}`,
      detail: "The label didn’t say what it is",
      href: boxPage(unnamed[0].id),
      button: "Name it",
    },
    toFinish && {
      key: "unfinished",
      title: `Finish ${boxNames(unfinished).toLowerCase()}`,
      detail: [
        unfinished.length > 1 && `Box ${toFinish.number} first.`,
        researchFailed(toFinish) ? "Needs a price from you" : `Needs ${missingText(toFinish)}`,
      ]
        .filter(Boolean)
        .join(" "),
      href: finishStep(toFinish).href,
      button: finishStep(toFinish).label,
    },
    ready[0] && {
      key: "ready",
      title: `Export ${ready.length === 1 ? itemName(ready[0]) : plural(ready.length, "box")}`,
      detail: `You’d make about ${dollars(madeCents(ready) / 100)}${ready.every(({ shipping_estimate }) => shipping_estimate) ? "" : " before shipping"}`,
      href: openBoxes(ready, "ready"),
      button: ready.length === 1 ? "Export" : `Export ${ready.length}`,
      isForOwner: true,
      run: () => exportItems(ready),
    },
    waiting[0] && {
      key: "upload",
      title: `${goesLive ? "Upload" : "Publish"} ${boxNames(waiting).toLowerCase()} ${goesLive ? "to" : "on"} eBay`,
      detail: goesLive
        ? `Before ${showMoment(goesLive)}, when ${waiting.length === 1 ? "it goes" : "they go"} live`
        : `Finish the draft there, then mark ${them(waiting)} listed`,
      href: "/exports",
      button: "Mark listed",
      run: () => moveItems(waiting, "listed"),
    },
  ];
  return cards.filter((card) => card !== undefined);
}
