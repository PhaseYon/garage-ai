"use client";

import Link from "next/link";
import { useEffect, useState } from "react";
import { Icon } from "@/components/icon";
import { Thumbnail } from "@/components/thumbnail";
import {
  Button,
  buttonClass,
  cardClass,
  ErrorText,
  LoadingRows,
  OutsideLink,
  Page,
} from "@/components/ui";
import { useApi } from "@/lib/cache";
import {
  canChooseFolder,
  chooseFolder,
  type Folder,
  forgetFolder,
  prepareFolder,
  savedFolder,
  saveExport,
} from "@/lib/exports";
import { fromNow, listed, plural, showMoment } from "@/lib/format";
import { useAction, useBrowserCheck, useNow } from "@/lib/hooks";
import { boxNames, boxPage, itemName, statusText, TABS } from "@/lib/items";
import { useMe } from "@/lib/me";
import { EXPORTS, ITEMS, moveItems, undoExport } from "@/lib/moves";
import { ask } from "@/lib/questions";
import { attempt, toast } from "@/lib/toasts";
import type { Export, Item } from "@/lib/types";

interface Batch {
  file: Export;
  boxes: Item[];
}

const isWaiting = ({ status }: Item) => status === "exported";

function UploadSteps({ goesLive }: { goesLive: boolean }) {
  const steps = [
    {
      title: "Upload the file",
      text: "Don’t open it in Excel first. That can break it.",
      href: "https://www.ebay.com/sh/reports/uploads",
      link: "eBay uploads",
    },
    goesLive
      ? {
          title: "Look them over",
          text: "Delete anything wrong. The rest go live by themselves.",
          href: "https://www.ebay.com/sh/lst/scheduled",
          link: "Scheduled",
        }
      : {
          title: "Finish the drafts",
          text: "Add the photos on eBay and check the condition, then publish.",
          href: "https://www.ebay.com/sh/lst/drafts",
          link: "Drafts",
        },
  ];
  return (
    <ol className="grid gap-x-8 gap-y-5 lg:grid-cols-3">
      {steps.map(({ title, text, href, link }, index) => (
        <li
          key={title}
          className="flex items-center justify-between gap-4 lg:flex-col lg:items-start lg:justify-start"
        >
          <div>
            <h3>
              {index + 1}. {title}
            </h3>
            <p className="text-soft">{text}</p>
          </div>
          <OutsideLink href={href} className={buttonClass("card")}>
            {link}
          </OutsideLink>
        </li>
      ))}
      <li>
        <h3>3. Mark them listed here</h3>
        <p className="text-soft">Then this app tracks them until they’re shipped.</p>
      </li>
    </ol>
  );
}

const countStages = (boxes: Item[]) =>
  TABS.slice(1)
    .map(({ label, matches }) => [boxes.filter(matches).length, label.toLowerCase()] as const)
    .filter(([count]) => count)
    .map(([count, label]) => `${count} ${label}`);

function BatchCard({ batch: { file, boxes } }: { batch: Batch }) {
  const { canEdit, isOwner } = useMe();
  const now = useNow();
  const waiting = boxes.filter(isWaiting);
  const [isOpen, setIsOpen] = useState(waiting.length > 0);
  const { busy, run } = useAction();
  const canUndo = isOwner && boxes.length > 0 && waiting.length === boxes.length;
  const gone = file.item_count - boxes.length;
  const isLive = !!file.starts_at && Date.parse(file.starts_at) <= now;

  const act = (work: () => Promise<unknown>) => void run(() => attempt(work));
  const downloadAgain = async () => toast({ text: await saveExport(file, boxes, await prepareFolder()) });
  const undo = async () => {
    const sure = await ask({
      title: `Undo this export of ${boxNames(boxes).toLowerCase()}?`,
      text: "They go back to Ready and this file is deleted here. If you already uploaded it to eBay, delete those listings there too.",
      yes: "Undo export",
    });
    if (!sure) return;
    await undoExport(file);
    toast({ text: `${boxNames(boxes)} back to ready` });
  };

  return (
    <li className="grid gap-4 border-b border-fill py-5">
      <div className="grid grid-cols-[minmax(0,1fr)_auto] items-center gap-x-4 gap-y-3 md:grid-cols-[minmax(0,1fr)_auto_3rem]">
        <div>
          <h3>
            Batch {file.batch}, {plural(file.item_count, "box")}
          </h3>
          <p className="text-soft">
            {[
              `Exported ${showMoment(file.created_at)}`,
              file.starts_at && `${isLive ? "Went" : "Goes"} live ${fromNow(file.starts_at, now)}`,
              listed([...countStages(boxes), ...(gone > 0 ? [`${gone} moved or deleted`] : [])]),
            ]
              .filter(Boolean)
              .join(". ")}
          </p>
        </div>
        <div className="flex flex-wrap gap-2 max-md:order-last max-md:col-span-2">
          {canEdit && waiting.length > 0 && (
            <Button
              variant="action"
              disabled={busy}
              onClick={() => act(() => moveItems(waiting, "listed"))}
            >
              {waiting.length === 1 ? "Mark listed" : `Mark ${waiting.length} listed`}
            </Button>
          )}
          <Button disabled={busy} onClick={() => act(downloadAgain)}>
            Download
          </Button>
          {canUndo && (
            <Button variant="plain" disabled={busy} onClick={() => act(undo)}>
              Undo
            </Button>
          )}
        </div>
        {boxes.length > 0 && (
          <Button
            variant="icon"
            aria-label={isOpen ? "Hide the boxes" : "Show the boxes"}
            aria-expanded={isOpen}
            className="max-md:-mr-3"
            onClick={() => setIsOpen(!isOpen)}
          >
            <Icon name="down" className={`size-5 transition-transform ${isOpen ? "rotate-180" : ""}`} />
          </Button>
        )}
      </div>
      {isOpen && (
        <ul className="grid gap-x-8 gap-y-3 md:grid-cols-2">
          {boxes.map((item) => (
            <li key={item.id}>
              <Link href={boxPage(item.id)} className="flex items-center gap-4 hover:text-accent">
                <Thumbnail item={item} className="size-14" />
                <span className="min-w-0">
                  <span className="line-clamp-1 wrap-anywhere">{itemName(item)}</span>
                  <span className="line-clamp-1 text-soft">{statusText(item, now)}</span>
                </span>
              </Link>
            </li>
          ))}
        </ul>
      )}
    </li>
  );
}

function SaveFolder() {
  const [folder, setFolder] = useState<Folder>();
  const { busy, error, run } = useAction();

  useEffect(() => {
    savedFolder().then(setFolder, () => undefined);
  }, []);

  const choose = () => run(async () => setFolder((await chooseFolder()) ?? folder));
  const forget = () =>
    run(async () => {
      await forgetFolder();
      setFolder(undefined);
    });

  return (
    <section className="grid justify-items-start gap-3">
      <h2>Where files go</h2>
      <p className="text-soft">
        {folder
          ? `New files go to your ${folder.name} folder. If the browser asks for permission, allow it, or the file goes to your downloads.`
          : "New files go to your downloads. You can pick a folder for them instead."}
      </p>
      <ErrorText>{error}</ErrorText>
      <div className="flex flex-wrap gap-3">
        <Button disabled={busy} onClick={choose}>
          {folder ? "Change folder" : "Choose a folder"}
        </Button>
        {folder && (
          <Button variant="plain" disabled={busy} onClick={forget}>
            Use my downloads
          </Button>
        )}
      </div>
    </section>
  );
}

export default function ExportsPage() {
  const { data: files, error } = useApi<Export[]>(EXPORTS);
  const { data: items } = useApi<Item[]>(ITEMS);
  const { me, canEdit } = useMe();
  const hasFolders = useBrowserCheck(canChooseFolder);

  const batches = files?.map((file) => ({
    file,
    boxes: items?.filter((item) => item.export?.id === file.id) ?? [],
  }));
  const isUploading = batches?.some(({ boxes }) => boxes.some(isWaiting));
  const steps = <UploadSteps goesLive={!!me?.goes_live} />;

  return (
    <Page title="Exports">
      {canEdit &&
        (isUploading ? (
          <section className={`${cardClass} grid gap-5`}>
            <h2>Get them on eBay</h2>
            {steps}
          </section>
        ) : (
          <details className={cardClass}>
            <summary className="cursor-pointer text-xl font-light">How to get a file on eBay</summary>
            <div className="pt-5">{steps}</div>
          </details>
        ))}
      <section className="grid gap-2">
        <h2>Your files</h2>
        {!batches && <LoadingRows error={error} />}
        {batches?.length === 0 && (
          <div className="grid justify-items-start gap-4">
            <p className="text-soft">
              None yet. When boxes are ready, Export puts them all in one file for eBay.
            </p>
            <Link href="/boxes?show=ready#boxes" className={buttonClass()}>
              See ready boxes
            </Link>
          </div>
        )}
        <ul>
          {batches?.map((batch) => (
            <BatchCard key={batch.file.id} batch={batch} />
          ))}
        </ul>
      </section>
      {hasFolders && <SaveFolder />}
    </Page>
  );
}
