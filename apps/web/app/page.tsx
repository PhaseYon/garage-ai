"use client";

import Link from "next/link";
import { useState } from "react";
import { BarcodeInput } from "@/components/barcode-input";
import { type Box, BoxDetails } from "@/components/box-details";
import { ItemSummary } from "@/components/item-summary";
import { Button, Card, ErrorText, linkClass } from "@/components/ui";
import { api, ApiError, errorMessage, uploadPhoto } from "@/lib/api";
import { useAction } from "@/lib/hooks";
import type { Item } from "@/lib/types";

const RECENT = 5;

type SavedBox = Box & { state: "saving" | "saved" | "failed"; error?: string };

async function saveBox({ item, condition, photo }: Box): Promise<void> {
  if (condition !== item.condition) await api(`/items/${item.id}`, "PATCH", { condition });
  if (photo) await uploadPhoto(item.id, photo);
}

function existingItems(error: unknown): Item[] | undefined {
  if (!(error instanceof ApiError)) return undefined;
  return (error.body as { existing_items?: Item[] } | null)?.existing_items;
}

export default function ScanPage() {
  const scanning = useAction();
  const [item, setItem] = useState<Item>();
  const [duplicate, setDuplicate] = useState<{ code: string; items: Item[] }>();
  const [boxes, setBoxes] = useState<SavedBox[]>([]);
  const [cameraOn, setCameraOn] = useState(false);
  const [lastCode, setLastCode] = useState<string>();

  const scan = (code: string, confirmDuplicate = false) =>
    scanning.run(async () => {
      setLastCode(code);
      try {
        const body = { upc: code, confirm_duplicate: confirmDuplicate };
        setItem(await api<Item>("/items/scan", "POST", body));
        setDuplicate(undefined);
      } catch (error) {
        const items = existingItems(error);
        if (!items) throw error;
        setDuplicate({ code, items });
      }
    });

  const save = async (box: Box) => {
    const put = (saved: SavedBox) =>
      setBoxes((current) =>
        current.some((other) => other.item.id === box.item.id)
          ? current.map((other) => (other.item.id === box.item.id ? saved : other))
          : [saved, ...current],
      );
    put({ ...box, state: "saving" });
    try {
      await saveBox(box);
      put({ ...box, state: "saved", photo: undefined });
    } catch (error) {
      put({ ...box, state: "failed", error: errorMessage(error) });
    }
  };

  const finish = (box: Box) => {
    setItem(undefined);
    void save(box);
  };

  return (
    <>
      <h1 className="text-2xl font-semibold">Scan a box</h1>
      {item ? (
        <BoxDetails item={item} onDone={finish} />
      ) : duplicate ? (
        <Card title="You already have this one">
          {duplicate.items.map((existing) => (
            <ItemSummary key={existing.id} item={existing} />
          ))}
          <div className="flex flex-wrap gap-2">
            <Button
              variant="primary"
              disabled={scanning.busy}
              onClick={() => scan(duplicate.code, true)}
            >
              Add another
            </Button>
            <Button onClick={() => setDuplicate(undefined)}>Cancel</Button>
          </div>
        </Card>
      ) : (
        <Card>
          <BarcodeInput
            busy={scanning.busy}
            cameraOn={cameraOn}
            lastCode={lastCode}
            onCameraToggle={() => setCameraOn(!cameraOn)}
            onCode={scan}
          />
        </Card>
      )}
      <ErrorText>{scanning.error}</ErrorText>
      {boxes.length > 0 && (
        <Card title={`Added this session: ${boxes.length}`}>
          <ul className="divide-y divide-line">
            {boxes
              .filter((box, index) => box.state === "failed" || index < RECENT)
              .map((box) => (
                <li key={box.item.id} className="flex flex-wrap items-center gap-x-3">
                  <Link
                    href={`/items/${box.item.id}`}
                    className={`${linkClass} flex min-h-11 items-center font-mono`}
                  >
                    {box.item.upc}
                  </Link>
                  {box.state === "failed" ? (
                    <>
                      <ErrorText>Not saved. {box.error}</ErrorText>
                      <Button onClick={() => save(box)}>Try again</Button>
                    </>
                  ) : (
                    <span className="text-muted">{box.state === "saving" ? "Saving…" : "Saved"}</span>
                  )}
                </li>
              ))}
          </ul>
        </Card>
      )}
    </>
  );
}
