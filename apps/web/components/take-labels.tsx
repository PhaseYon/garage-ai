"use client";

import { type ComponentProps, type ReactNode, useState } from "react";
import { TakePhoto } from "./take-photo";
import { Button } from "./ui";

const MAX_LABELS = 5;

export function TakeLabels({
  onDone,
  children,
  ...camera
}: Pick<ComponentProps<typeof TakePhoto>, "phoneCamera" | "onPhoneCamera"> & {
  onDone: (labels: File[]) => void;
  children?: ReactNode;
}) {
  const [labels, setLabels] = useState<File[]>([]);

  if (labels.length) {
    return (
      <TakePhoto
        key={labels.length}
        {...camera}
        title="Photograph another label"
        hint={`${labels.length} of up to ${MAX_LABELS} taken for this box.`}
        check="Is the text sharp?"
        onDone={(label) => onDone([...labels, label])}
        onAnother={
          labels.length + 1 < MAX_LABELS ? (label) => setLabels([...labels, label]) : undefined
        }
      >
        <Button variant="plain" onClick={() => onDone(labels)}>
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
      onDone={(label) => onDone([label])}
      onAnother={(label) => setLabels([label])}
    >
      {children}
    </TakePhoto>
  );
}
