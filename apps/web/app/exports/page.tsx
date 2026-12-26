"use client";

import Link from "next/link";
import { useEffect, useState } from "react";
import { Button, Content, Dock, ErrorText, linkClass, OutsideLink, StatusText } from "@/components/ui";
import {
  canChooseFolder,
  chooseFolder,
  type Folder,
  forgetFolder,
  savedFolder,
  saveExport,
  writableFolder,
} from "@/lib/exports";
import { useAction, useApi, useBrowserCheck } from "@/lib/hooks";
import { plural } from "@/lib/items";
import type { Export } from "@/lib/types";

export default function ExportsPage() {
  const { data: exports, error } = useApi<Export[]>("/exports");
  const action = useAction();
  const [result, setResult] = useState<string>();
  const [folder, setFolder] = useState<Folder>();
  const folderSupported = useBrowserCheck(canChooseFolder);

  useEffect(() => {
    savedFolder().then(setFolder, () => undefined);
  }, []);

  const pickFolder = () => action.run(async () => setFolder((await chooseFolder()) ?? folder));
  const dropFolder = () =>
    action.run(async () => {
      await forgetFolder();
      setFolder(undefined);
    });
  const downloadAgain = (file: Export) =>
    action.run(async () => setResult(await saveExport(file, await writableFolder())));

  return (
    <>
      <Content className="gap-y-10 lg:grid-cols-2 lg:gap-x-16">
        <section className="grid content-start gap-4 lg:row-span-2">
          <h2>Past files</h2>
          <StatusText>{result}</StatusText>
          <ErrorText>{action.error ?? error}</ErrorText>
          {!exports && !error && <StatusText>Loading…</StatusText>}
          {exports?.length === 0 && (
            <p className="text-soft">
              None yet. Approve some items, then{" "}
              <Link href="/items?stage=approved" className={linkClass}>
                export them from Items
              </Link>
              .
            </p>
          )}
          <ul className="grid gap-6">
            {exports?.map((file) => (
              <li key={file.id} className="flex flex-wrap items-center justify-between gap-x-4 gap-y-2">
                <span>
                  {new Date(file.created_at).toLocaleString([], {
                    dateStyle: "medium",
                    timeStyle: "short",
                  })}
                  <span className="block text-soft">{plural(file.item_count, "item")}</span>
                </span>
                <Button disabled={action.busy} onClick={() => downloadAgain(file)}>
                  Download again
                </Button>
              </li>
            ))}
          </ul>
        </section>
        <section className="grid gap-4">
          <h2>Upload to eBay</h2>
          <ol className="grid list-decimal gap-4 pl-5 marker:text-soft">
            <li>
              Upload the file on{" "}
              <OutsideLink href="https://www.ebay.com/sh/reports/uploads">
                Seller Hub uploads
              </OutsideLink>
              . Don&apos;t open and re-save it in Excel first, because that can drop leading zeros
              from barcodes.
            </li>
            <li>
              Open{" "}
              <OutsideLink href="https://www.ebay.com/sh/lst/drafts">your eBay drafts</OutsideLink>,
              add the photos there, and publish. The file can&apos;t carry photos.
            </li>
            <li>Come back and mark each item as listed.</li>
          </ol>
        </section>
        {folderSupported && (
          <section className="grid gap-4">
            <h2>Save folder</h2>
            <p>{folder ? `New files go to ${folder.name}.` : "Files go to your normal downloads."}</p>
            <div className="flex flex-wrap gap-4">
              <Button disabled={action.busy} onClick={pickFolder}>
                Choose folder
              </Button>
              {folder && (
                <Button disabled={action.busy} onClick={dropFolder}>
                  Use normal downloads
                </Button>
              )}
            </div>
          </section>
        )}
      </Content>
      <Dock />
    </>
  );
}
