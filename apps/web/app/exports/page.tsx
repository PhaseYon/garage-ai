"use client";

import { useEffect, useState } from "react";
import { Button, Card, ErrorText, OutsideLink, StatusText } from "@/components/ui";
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
      <h1 className="text-2xl font-semibold">Exports</h1>
      <Card title="Upload to eBay">
        <ol className="grid list-decimal gap-2 pl-5">
          <li>
            Upload the file on{" "}
            <OutsideLink href="https://www.ebay.com/sh/reports/uploads">
              Seller Hub uploads
            </OutsideLink>
            . Don&apos;t open and re-save it in Excel first, because that can drop leading zeros from
            barcodes.
          </li>
          <li>
            Open{" "}
            <OutsideLink href="https://www.ebay.com/sh/lst/drafts">your eBay drafts</OutsideLink>,
            add the photos there, and publish. The file can&apos;t carry photos.
          </li>
          <li>Come back and mark each item as listed.</li>
        </ol>
      </Card>
      {folderSupported && (
        <Card title="Save folder">
          <p>{folder ? `New files go to ${folder.name}.` : "Files go to your normal downloads."}</p>
          <div className="flex flex-wrap gap-2">
            <Button disabled={action.busy} onClick={pickFolder}>
              Choose folder
            </Button>
            {folder && (
              <Button disabled={action.busy} onClick={dropFolder}>
                Use normal downloads
              </Button>
            )}
          </div>
        </Card>
      )}
      <Card title="Past files">
        <StatusText>{result}</StatusText>
        <ErrorText>{action.error ?? error}</ErrorText>
        {exports?.length === 0 && (
          <p className="text-muted">None yet. Approve some items, then export them from Items.</p>
        )}
        <ul className="divide-y divide-line">
          {exports?.map((file) => (
            <li key={file.id} className="flex flex-wrap items-center justify-between gap-2 py-2">
              <span>
                {new Date(file.created_at).toLocaleString([], {
                  dateStyle: "medium",
                  timeStyle: "short",
                })}
                <span className="block text-sm text-muted">{plural(file.item_count, "item")}</span>
              </span>
              <Button disabled={action.busy} onClick={() => downloadAgain(file)}>
                Download again
              </Button>
            </li>
          ))}
        </ul>
      </Card>
    </>
  );
}
