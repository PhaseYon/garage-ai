"use client";

import Image from "next/image";
import { useState } from "react";
import { api, uploadPhoto } from "@/lib/api";
import { useAction } from "@/lib/hooks";
import { isEditable } from "@/lib/items";
import { saveItems } from "@/lib/moves";
import { ask } from "@/lib/questions";
import { attempt } from "@/lib/toasts";
import type { FullItem, Item } from "@/lib/types";
import { Icon } from "./icon";
import { Button, PhotoButton, type Variant } from "./ui";

export function AddPhoto({
  item,
  variant,
  className,
}: {
  item: Item;
  variant?: Variant;
  className?: string;
}) {
  const { busy, run } = useAction();
  const add = (photo: File) =>
    run(() => attempt(async () => saveItems([await uploadPhoto(item.id, photo)])));
  return (
    <PhotoButton
      label={busy ? "Adding…" : "Add a photo"}
      variant={variant}
      className={className}
      disabled={busy}
      onPick={add}
    />
  );
}

export function LabelPhotos({ labels, startsOpen }: { labels: string[]; startsOpen?: boolean }) {
  const [links] = useState(labels);
  if (!links.length) return null;
  return (
    <details open={startsOpen}>
      <summary className="flex min-h-12 w-fit cursor-pointer items-center underline underline-offset-4">
        {links.length === 1 ? "See the label photo" : `See the ${links.length} label photos`}
      </summary>
      <p className="pb-3 text-soft">Only people in this garage can see these.</p>
      <div className="grid gap-3">
        {links.map((link, index) => (
          <Image
            key={index}
            src={link}
            alt={`Label ${index + 1}`}
            width={640}
            height={640}
            unoptimized
            className="h-auto w-full rounded-2xl bg-fill"
          />
        ))}
      </div>
    </details>
  );
}

export function ItemPhotos({ item, canEdit }: { item: Item; canEdit: boolean }) {
  const { busy, run } = useAction();
  const canChange = canEdit && isEditable(item);

  const remove = async (id: string) => {
    const sure = await ask({
      title: "Delete this photo?",
      text: "It can’t be brought back, but you can take a new one.",
      yes: "Delete",
    });
    if (!sure) return;
    await run(() =>
      attempt(async () => saveItems([await api<FullItem>(`/photos/${id}`, "DELETE")])),
    );
  };

  return (
    <ul
      id="photos"
      aria-label="Photos"
      className="hide-scrollbar -mx-5 flex scroll-mt-24 snap-x scroll-px-5 gap-3 overflow-x-auto px-5 md:mx-0 md:grid md:grid-cols-3 md:px-0"
    >
      {item.photos.map(({ id, url }, index) => (
        <li key={id} className="relative shrink-0 snap-start">
          <a href={url} target="_blank" rel="noopener noreferrer">
            <Image
              src={url}
              alt={`Photo ${index + 1}`}
              width={400}
              height={400}
              className="aspect-square w-40 rounded-2xl bg-fill object-cover md:w-full"
            />
          </a>
          {canChange && (
            <Button
              variant="icon"
              disabled={busy}
              aria-label={`Delete photo ${index + 1}`}
              className="absolute top-1.5 right-1.5 bg-white/90 hover:bg-white!"
              onClick={() => remove(id)}
            >
              <Icon name="close" className="size-5" />
            </Button>
          )}
        </li>
      ))}
      {canChange && (
        <li className="relative shrink-0">
          <AddPhoto item={item} variant="tile" />
        </li>
      )}
      {!canChange && !item.photos.length && <li className="text-soft">No photos</li>}
    </ul>
  );
}
