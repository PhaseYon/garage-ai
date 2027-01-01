"use client";

import { redirect, useSearchParams } from "next/navigation";
import { Suspense, useState } from "react";
import { Icon } from "@/components/icon";
import { ScanStep } from "@/components/scan-step";
import { TakeLabels } from "@/components/take-labels";
import { Button, LoadingRows } from "@/components/ui";
import { useApi } from "@/lib/cache";
import { useAction, useGoBack } from "@/lib/hooks";
import { boxPage } from "@/lib/items";
import { useMe } from "@/lib/me";
import { itemPath, replaceLabels } from "@/lib/moves";
import type { FullItem } from "@/lib/types";

function NewLabels({ item }: { item: FullItem }) {
  const [phoneCamera, setPhoneCamera] = useState(false);
  const [labels, setLabels] = useState<File[]>();
  const { error, run } = useAction();
  const goBack = useGoBack();
  const leave = () => goBack(boxPage(item.id));

  const send = (taken: File[]) => {
    setLabels(taken);
    void run(async () => {
      await replaceLabels(item, taken);
      leave();
    });
  };

  return (
    <div className="flex flex-col gap-3 pt-3 md:mx-auto md:w-full md:max-w-xl md:pt-6 md:pb-20">
      <div className="flex min-h-12 items-center justify-between gap-2 px-5 md:px-0">
        <p>
          <strong className="font-semibold">Box {item.number}</strong> keeps its number
        </p>
        <Button onClick={leave}>Cancel</Button>
      </div>
      {labels ? (
        <ScanStep
          view={<Icon name="box" className="size-16 text-line" />}
          title={error ? "Not sent yet" : "Sending the label…"}
          hint={error}
        >
          <Button variant="step" disabled={!error} onClick={() => send(labels)}>
            Try again
          </Button>
          <Button variant="plain" disabled={!error} onClick={() => setLabels(undefined)}>
            Retake photo
          </Button>
        </ScanStep>
      ) : (
        <TakeLabels phoneCamera={phoneCamera} onPhoneCamera={setPhoneCamera} onDone={send} />
      )}
    </div>
  );
}

function OpenBox() {
  const id = useSearchParams().get("id") ?? "";
  const { canEdit } = useMe();
  const { data: item, error } = useApi<FullItem>(itemPath(id));
  if (!id || !canEdit) redirect(id ? boxPage(id) : "/boxes");
  if (item) return <NewLabels item={item} />;
  return (
    <div className="px-5 pt-20 md:px-0">
      <LoadingRows error={error} />
    </div>
  );
}

export default function NewLabelsPage() {
  return (
    <Suspense>
      <OpenBox />
    </Suspense>
  );
}
