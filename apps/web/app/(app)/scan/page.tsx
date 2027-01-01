"use client";

import { useState } from "react";
import { NameForm } from "@/components/product-name";
import { LastBox, ScannedToday } from "@/components/scanned-today";
import { ShelfPicker, useShelf } from "@/components/shelf-picker";
import { TakePhoto } from "@/components/take-photo";
import { Button, Message, Popup } from "@/components/ui";
import { addPhoto, startBox, useBoxes } from "@/lib/boxes";
import { useMe } from "@/lib/me";

const MAX_LABELS = 5;

function Steps({ garage, shelf }: { garage: string; shelf?: string }) {
  const last = useBoxes().findLast((saved) => saved.garage === garage);
  const [labels, setLabels] = useState<File[]>([]);
  const [box, setBox] = useState<string>();
  const [phoneCamera, setPhoneCamera] = useState(false);
  const camera = {
    phoneCamera,
    onPhoneCamera: setPhoneCamera,
    note: box || labels.length ? undefined : <LastBox key={last?.id} box={last} />,
  };

  const start = (finished: File[]) => {
    setBox(startBox({ garage, labels: finished, shelf }));
    setLabels([]);
  };

  if (box !== undefined) {
    return (
      <TakePhoto
        key="box"
        {...camera}
        title="Photograph the closed box"
        hint="Buyers see this one, so keep the labels out of it."
        check="Good for the listing?"
        onDone={(photo) => {
          addPhoto(box, photo);
          setBox(undefined);
        }}
      >
        <Button variant="plain" onClick={() => setBox(undefined)}>
          Skip photo
        </Button>
      </TakePhoto>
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
      >
        <Button variant="plain" onClick={() => start(labels)}>
          No more labels
        </Button>
      </TakePhoto>
    );
  }

  return (
    <TakePhoto
      key="label"
      {...camera}
      title="Photograph the label"
      hint="Get the name or part number close and sharp."
      check="Is the text sharp?"
      onDone={(label) => start([label])}
      onAnother={(label) => setLabels([label])}
    >
      <Popup title="No label?" trigger="Type the name instead" variant="plain" startsTyping>
        <div className="px-4 pb-3 md:px-3">
          <NameForm
            button="Next"
            onSubmit={(product_name) => setBox(startBox({ garage, product_name, shelf }))}
          />
        </div>
      </Popup>
    </TakePhoto>
  );
}

export default function ScanPage() {
  const { garage, canEdit } = useMe();
  const [shelf, setShelf] = useShelf(garage);

  if (!garage || !canEdit) {
    return (
      <Message title="You can’t add boxes here">
        <p className="text-soft">Ask the owner of {garage?.name} to let you make changes.</p>
      </Message>
    );
  }
  return (
    <div className="flex flex-col gap-3 pt-3 md:mx-auto md:w-full md:max-w-xl md:pt-6 md:pb-20">
      <div className="flex flex-wrap justify-between gap-2 px-5 md:px-0">
        <ShelfPicker shelf={shelf} onPick={setShelf} />
        <ScannedToday />
      </div>
      <Steps garage={garage.id} shelf={shelf || undefined} />
    </div>
  );
}
