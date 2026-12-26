"use client";

import { useState } from "react";
import { useIsPhone } from "@/lib/hooks";
import { CONDITION_LABELS } from "@/lib/items";
import type { Condition, Item } from "@/lib/types";
import { Button, Card, PhotoButton } from "./ui";

const CONDITIONS = Object.entries(CONDITION_LABELS) as [Condition, string][];

export interface Box {
  item: Item;
  condition: Condition;
  photo?: File;
}

export function BoxDetails({ item, onDone }: { item: Item; onDone: (box: Box) => void }) {
  const isPhone = useIsPhone();
  const [photo, setPhoto] = useState<File>();
  const [condition, setCondition] = useState<Condition>();

  const pickPhoto = (picked: File) => {
    if (condition) onDone({ item, condition, photo: picked });
    else setPhoto(picked);
  };
  const pickCondition = (picked: Condition) => {
    if (photo) onDone({ item, condition: picked, photo });
    else setCondition(picked);
  };

  return (
    <Card title="Photo and condition">
      <p className="font-mono text-muted">{item.upc}</p>
      <PhotoButton
        label={photo ? "Photo added. Change it" : isPhone ? "Take a photo" : "Upload a photo"}
        useCamera={isPhone}
        variant={photo ? "secondary" : "primary"}
        className={photo ? "" : "min-h-24 text-lg"}
        onPick={pickPhoto}
      />
      <div role="group" aria-label="Condition" className="grid grid-cols-2 gap-2 sm:grid-cols-4">
        {CONDITIONS.map(([value, label]) => (
          <Button
            key={value}
            aria-pressed={condition === value}
            className="min-h-14"
            onClick={() => pickCondition(value)}
          >
            {label}
          </Button>
        ))}
      </div>
      <Button onClick={() => onDone({ item, condition: condition ?? item.condition, photo })}>
        {photo ? "Skip condition" : "Skip photo"}
      </Button>
    </Card>
  );
}
