"use client";

import Link from "next/link";
import { useEffect, useState } from "react";
import { Button, Content, ErrorText, linkClass, Loading, OutsideLink, StatusText } from "@/components/ui";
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

const showTime = (time: string) =>
  new Date(time).toLocaleString([], { dateStyle: "medium", timeStyle: "short" });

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

  const startsAt = exports?.[0]?.starts_at;

  return (
    <Content className="gap-y-10 lg:grid-cols-2 lg:gap-x-16">
      <section className="grid content-start gap-4 lg:row-span-2">
        <h2>Past files</h2>
        <StatusText>{result}</StatusText>
        <ErrorText>{action.error}</ErrorText>
        <Loading error={error} done={!!exports} />
        {exports?.length === 0 && (
          <p className="text-soft">
            None yet.{" "}
            <Link href="/boxes" className={linkClass}>
              Export your boxes from Home
            </Link>
            .
          </p>
        )}
        <ul className="grid gap-6">
          {exports?.map((file) => (
            <li key={file.id} className="flex flex-wrap items-center justify-between gap-x-4 gap-y-2">
              <span>
                {showTime(file.created_at)}
                <span className="block text-soft">
                  {plural(file.item_count, "item")}
                  {file.starts_at && ` · Goes live ${showTime(file.starts_at)}`}
                </span>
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
            . Don&apos;t open and re-save it in Excel first, because that can change the file.
            {startsAt && ` Upload it before ${showTime(startsAt)}, when the listings are set to go live.`}
          </li>
          {startsAt ? (
            <li>
              Look over{" "}
              <OutsideLink href="https://www.ebay.com/sh/lst/scheduled">
                your scheduled listings
              </OutsideLink>{" "}
              and delete anything wrong. The rest go live by themselves.
            </li>
          ) : (
            <li>
              Open{" "}
              <OutsideLink href="https://www.ebay.com/sh/lst/drafts">your eBay drafts</OutsideLink>,
              add the photos there, and publish. Set the condition there too if it&apos;s open box or
              for parts.
            </li>
          )}
          <li>Come back and mark each item as listed.</li>
        </ol>
        <p>
          <Link href="/#demo" className={linkClass}>
            Watch the whole process
          </Link>
        </p>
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
  );
}
