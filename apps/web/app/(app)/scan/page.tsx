"use client";

import { useState } from "react";
import { BarcodeInput, type ScanMode } from "@/components/barcode-input";
import { BoxPhoto } from "@/components/box-photo";
import { ItemRow } from "@/components/item-row";
import { Step } from "@/components/step";
import { Button } from "@/components/ui";
import { UnnamedBox } from "@/components/unnamed-box";
import { api, ApiError } from "@/lib/api";
import { type Box, saveBox, useBoxes } from "@/lib/boxes";
import { useAction } from "@/lib/hooks";
import type { Condition, Item } from "@/lib/types";

const SAVED_TITLES = { saving: "Saving box…", saved: "Box saved", failed: "Photo not saved" };

function existingItems(error: unknown): Item[] | undefined {
  if (!(error instanceof ApiError)) return undefined;
  return (error.body as { existing_items?: Item[] } | null)?.existing_items;
}

export default function ScanPage() {
  const scanning = useAction();
  const boxes = useBoxes();
  const [item, setItem] = useState<Item>();
  const [duplicate, setDuplicate] = useState<{ code: string; items: Item[] }>();
  const [condition, setCondition] = useState<Condition>("new");
  const [mode, setMode] = useState<ScanMode>("camera");
  const [lastCode, setLastCode] = useState<string>();
  const [lastId, setLastId] = useState<string>();
  const lastBox = boxes.find((box) => box.item.id === lastId);
  const problem = scanning.error ? { title: "Box not added", hint: scanning.error } : undefined;

  const scan = (code: string, confirmDuplicate = false) =>
    scanning.run(async () => {
      setLastCode(code);
      try {
        const body = { upc: code, condition, confirm_duplicate: confirmDuplicate };
        setItem(await api<Item>("/items/scan", "POST", body));
        setDuplicate(undefined);
      } catch (error) {
        const items = existingItems(error);
        if (!items) throw error;
        setDuplicate({ code, items });
      }
    });

  const changeMode = (next: ScanMode) => {
    scanning.clearError();
    setMode(next);
  };

  const finish = (box: Box) => {
    setItem(undefined);
    setLastId(box.item.id);
    void saveBox(box);
  };

  if (item) return <BoxPhoto item={item} onDone={finish} />;

  if (duplicate) {
    return (
      <Step
        title={problem?.title ?? "You already have this one"}
        hint={problem?.hint ?? `Barcode ${duplicate.code}`}
        action={
          <Button variant="dot" disabled={scanning.busy} onClick={() => scan(duplicate.code, true)}>
            {scanning.busy ? "Adding…" : "Add\nanother"}
          </Button>
        }
        under={
          <Button variant="plain" onClick={() => setDuplicate(undefined)}>
            Cancel
          </Button>
        }
      >
        <div className="px-8 md:px-0">
          {duplicate.items.map((existing) => (
            <ItemRow key={existing.id} item={existing} />
          ))}
        </div>
      </Step>
    );
  }

  return (
    <>
      <UnnamedBox />
      <BarcodeInput
        mode={mode}
        condition={condition}
        busy={scanning.busy}
        problem={problem}
        savedTitle={lastBox && SAVED_TITLES[lastBox.state]}
        lastCode={lastCode}
        onModeChange={changeMode}
        onConditionChange={setCondition}
        onCode={scan}
      />
    </>
  );
}
