"use client";

import Image from "next/image";
import { useEffect, useState } from "react";
import type { Box } from "@/lib/boxes";
import { useIsPhone } from "@/lib/hooks";
import { CONDITION_LABELS } from "@/lib/items";
import type { Condition, Item } from "@/lib/types";
import { Icon } from "./icon";
import { Step } from "./step";
import { Button, PhotoButton } from "./ui";

const CONDITIONS = Object.entries(CONDITION_LABELS) as [Condition, string][];

export function BoxDetails({ item, onDone }: { item: Item; onDone: (box: Box) => void }) {
  const isPhone = useIsPhone();
  const [photo, setPhoto] = useState<{ file: File; url: string }>();
  const [skipped, setSkipped] = useState(false);
  const hint = `Barcode ${item.upc}`;

  useEffect(() => () => URL.revokeObjectURL(photo?.url ?? ""), [photo]);

  const photoButton = (label: string, variant: "dot" | "plain") => (
    <PhotoButton
      label={label}
      useCamera={isPhone}
      variant={variant}
      onPick={(file) => setPhoto({ file, url: URL.createObjectURL(file) })}
    />
  );

  if (!photo && !skipped) {
    return (
      <Step
        title={isPhone ? "Photograph the box" : "Add a photo of the box"}
        hint={hint}
        view={<Icon name="box" large />}
        action={photoButton(isPhone ? "Take\nphoto" : "Upload\nphoto", "dot")}
        under={
          <Button variant="plain" onClick={() => setSkipped(true)}>
            Skip photo
          </Button>
        }
      />
    );
  }

  return (
    <Step
      title="What condition?"
      hint={hint}
      view={
        photo ? (
          <Image src={photo.url} alt="Photo of the box" fill unoptimized className="object-cover md:object-contain" />
        ) : (
          <Icon name="box" large />
        )
      }
      under={photoButton(
        `${photo ? (isPhone ? "Retake" : "Change") : isPhone ? "Take" : "Upload"} photo`,
        "plain",
      )}
    >
      <div
        role="group"
        aria-label="Condition"
        className="mx-auto grid w-76 grid-cols-2 justify-items-center gap-4 pb-2 md:mx-0 md:w-auto md:grid-cols-[repeat(4,8rem)]"
      >
        {CONDITIONS.map(([value, label]) => (
          <Button
            key={value}
            variant="choice"
            onClick={() => onDone({ item, condition: value, photo: photo?.file })}
          >
            {label.replace(" ", "\n")}
          </Button>
        ))}
      </div>
    </Step>
  );
}
