"use client";

import { useState } from "react";
import { NameForm } from "@/components/product-name";
import { TakePhoto } from "@/components/take-photo";
import { UnnamedBox } from "@/components/unnamed-box";
import { addPhoto, startBox, useBoxes } from "@/lib/boxes";

const MAX_LABELS = 5;
const LAST_BOX = { saving: "Saving the last box…", saved: "Last box saved.", failed: "" };

export default function ScanPage() {
  const last = useBoxes().at(-1);
  const [labels, setLabels] = useState<File[]>([]);
  const [box, setBox] = useState<number>();
  const [phoneCamera, setPhoneCamera] = useState(false);
  const camera = { phoneCamera, onPhoneCamera: setPhoneCamera };

  const start = (finished: File[]) => {
    setBox(startBox({ labels: finished }));
    setLabels([]);
  };

  if (box !== undefined) {
    return (
      <TakePhoto
        key="box"
        {...camera}
        title="Photograph the closed box"
        hint="Buyers will see this one, so keep the labels out."
        check="Good for the listing?"
        onDone={(photo) => {
          addPhoto(box, photo);
          setBox(undefined);
        }}
        onSkip={() => setBox(undefined)}
      />
    );
  }

  if (labels.length) {
    return (
      <TakePhoto
        key={labels.length}
        {...camera}
        title="Photograph another label"
        hint={`${labels.length} of up to ${MAX_LABELS} taken for this box.`}
        check="Is the text sharp?"
        onDone={(label) => start([...labels, label])}
        onAnother={
          labels.length + 1 < MAX_LABELS ? (label) => setLabels([...labels, label]) : undefined
        }
        onSkip={() => start(labels)}
        skip="No more labels"
      />
    );
  }

  return (
    <>
      <UnnamedBox />
      <TakePhoto
        key="label"
        {...camera}
        title="Photograph the label"
        hint={`${last ? LAST_BOX[last.state] : ""} Get the name or part number close and sharp.`.trim()}
        check="Is the text sharp?"
        onDone={(label) => start([label])}
        onAnother={(label) => setLabels([label])}
      >
        <NameForm
          label="Or type the product name"
          button="Next"
          onSubmit={(product_name) => setBox(startBox({ product_name }))}
        />
      </TakePhoto>
    </>
  );
}
