"use client";

import Image from "next/image";
import { api, uploadPhoto } from "@/lib/api";
import { useAction } from "@/lib/hooks";
import { isEditable } from "@/lib/items";
import type { Item } from "@/lib/types";
import { Button, Card, ErrorText, PhotoButton } from "./ui";

export function ItemPhotos({ item, onChange }: { item: Item; onChange: (item: Item) => void }) {
  const { busy, error, run } = useAction();

  const add = (photo: File) => run(async () => onChange(await uploadPhoto(item.id, photo)));
  const remove = (id: string) => {
    if (!confirm("Delete this photo?")) return;
    void run(async () => onChange(await api<Item>(`/photos/${id}`, "DELETE")));
  };

  return (
    <Card title="Photos">
      {item.photos.length > 0 && (
        <ul className="grid grid-cols-2 gap-3 sm:grid-cols-3">
          {item.photos.map(({ id }, index) => (
            <li key={id} className="grid gap-2">
              <a href={`/api/photos/${id}`} target="_blank" rel="noopener noreferrer">
                <Image
                  src={`/api/photos/${id}`}
                  alt={`Photo ${index + 1}`}
                  width={320}
                  height={320}
                  className="aspect-square w-full rounded-lg bg-page object-contain"
                />
              </a>
              {isEditable(item) && (
                <Button
                  variant="danger"
                  disabled={busy}
                  aria-label={`Delete photo ${index + 1}`}
                  onClick={() => remove(id)}
                >
                  Delete
                </Button>
              )}
            </li>
          ))}
        </ul>
      )}
      {isEditable(item) && (
        <PhotoButton label={busy ? "Working…" : "Add photo"} disabled={busy} onPick={add} />
      )}
      <ErrorText>{error}</ErrorText>
    </Card>
  );
}
