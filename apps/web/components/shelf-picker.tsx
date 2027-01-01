"use client";

import { useState } from "react";
import { useApi } from "@/lib/cache";
import { ITEMS } from "@/lib/moves";
import type { Garage, Item } from "@/lib/types";
import { Icon } from "./icon";
import { Button, closePopup, Field, Form, inputClass, Popup } from "./ui";

const MOST_SHOWN = 8;

export function useShelf(garage?: Garage) {
  const key = `shelf ${garage?.id}`;
  const [shelf, setShelf] = useState(() => sessionStorage.getItem(key) ?? "");
  const pick = (next: string) => {
    sessionStorage.setItem(key, next);
    setShelf(next);
  };
  return [shelf, pick] as const;
}

export function ShelfPicker({ shelf, onPick }: { shelf: string; onPick: (shelf: string) => void }) {
  const { data: items } = useApi<Item[]>(ITEMS);
  const used = [...new Set(items?.flatMap((item) => item.shelf ?? []))].slice(0, MOST_SHOWN);
  return (
    <Popup
      title="Where are these boxes going?"
      trigger={
        <>
          {shelf ? <span className="max-w-32 truncate">Shelf {shelf}</span> : "Set a shelf"}
          <Icon name="down" className="size-4" />
        </>
      }
      variant="pill"
      panelClass="from-left md:w-96"
      startsTyping={!used.length && !shelf}
    >
      <div className="grid gap-4 px-4 pb-2 md:px-3">
        <p>Every box you scan from now on gets this shelf, so you can find it when it sells.</p>
        {(used.length > 0 || shelf) && (
          <div className="flex flex-wrap gap-2">
            {used.map((name) => (
              <Button
                key={name}
                aria-pressed={name === shelf}
                className="aria-pressed:bg-tint aria-pressed:font-medium aria-pressed:text-accent"
                onClick={({ currentTarget }) => {
                  onPick(name);
                  closePopup(currentTarget);
                }}
              >
                {name}
              </Button>
            ))}
            {shelf && (
              <Button
                variant="plain"
                onClick={({ currentTarget }) => {
                  onPick("");
                  closePopup(currentTarget);
                }}
              >
                No shelf
              </Button>
            )}
          </div>
        )}
        <Form
          className="flex items-end gap-4"
          onSubmit={(form) => {
            onPick(String(new FormData(form).get("shelf")).trim());
            closePopup(form);
          }}
        >
          <Field label={used.length ? "Or a new shelf" : "Shelf"}>
            <input
              name="shelf"
              required
              maxLength={40}
              autoComplete="off"
              placeholder="For example: A3"
              className={inputClass}
            />
          </Field>
          <Button variant="action" type="submit">
            Use it
          </Button>
        </Form>
      </div>
    </Popup>
  );
}
