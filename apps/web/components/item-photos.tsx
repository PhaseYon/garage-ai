"use client";

import Image from "next/image";
import { api, uploadPhoto } from "@/lib/api";
import { useAction } from "@/lib/hooks";
import { isEditable } from "@/lib/items";
import type { Item } from "@/lib/types";
import { Button, ErrorText, PhotoButton } from "./ui";

export function ItemPhotos({ item, onChange }: { item: Item; onChange: (item: Item) => void }) {
  const { busy, error, run } = useAction();

  const add = (photo: File) => run(async () => onChange(await uploadPhoto(item.id, photo)));
  const remove = (id: string) => {
    if (!confirm("Delete this photo?")) return;
    void run(async () => onChange(await api<Item>(`/photos/${id}`, "DELETE")));
  };

  return (
    <div className="grid justify-items-start gap-4">
      {item.photos.length > 0 && (
        <ul className="grid w-full grid-cols-3 gap-4">
          {item.photos.map(({ id }, index) => (
            <li key={id} className="grid">
              <a href={`/api/photos/${id}`} target="_blank" rel="noopener noreferrer">
                <Image
                  src={`/api/photos/${id}`}
                  alt={`Photo ${index + 1}`}
                  width={320}
                  height={320}
                  className="aspect-square w-full rounded-lg bg-fill object-cover"
                />
              </a>
              {isEditable(item) && (
                <Button
                  variant="plain"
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
    </div>
  );
}
