"use client";

import { useState } from "react";
import { NameForm } from "@/components/product-name";
import { ScannedToday } from "@/components/scanned-today";
import { ShelfPicker, useShelf } from "@/components/shelf-picker";
import { TakeLabels } from "@/components/take-labels";
import { TakePhoto } from "@/components/take-photo";
import { Button, Message, Popup } from "@/components/ui";
import { WriteNumber } from "@/components/write-number";
import { addPhoto, startBox, useBoxes } from "@/lib/boxes";
import { useMe } from "@/lib/me";

function Steps({ garage, shelf }: { garage: string; shelf?: string }) {
  const boxes = useBoxes();
  const [started, setStarted] = useState<string>();
  const [isPhotographed, setIsPhotographed] = useState(false);
  const box = boxes.find(({ id }) => id === started);
  const [phoneCamera, setPhoneCamera] = useState(false);
  const camera = { phoneCamera, onPhoneCamera: setPhoneCamera };

  const start = (known: { labels: File[] } | { product_name: string }) => {
    setStarted(startBox({ garage, shelf, ...known }));
    setIsPhotographed(false);
  };

  if (box && isPhotographed) {
    return <WriteNumber box={box} onDone={() => setStarted(undefined)} />;
  }

  if (box) {
    return (
      <TakePhoto
        key="box"
        {...camera}
        title="Photograph the closed box"
        hint="Buyers see this one, so keep the labels out of it."
        check="Good for the listing?"
        onDone={(photo) => {
          addPhoto(box.id, photo);
          setIsPhotographed(true);
        }}
      >
        <Button variant="plain" onClick={() => setIsPhotographed(true)}>
          Skip photo
        </Button>
      </TakePhoto>
    );
  }

  return (
    <TakeLabels {...camera} onDone={(labels) => start({ labels })}>
      <Popup title="No label?" trigger="Type the name instead" variant="plain" startsTyping>
        <div className="px-4 pb-3 md:px-3">
          <NameForm
            button="Next"
            onSubmit={(product_name) => start({ product_name })}
          />
        </div>
      </Popup>
    </TakeLabels>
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
