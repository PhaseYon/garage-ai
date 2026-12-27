"use client";

import { useState } from "react";
import { api } from "@/lib/api";
import { useAction } from "@/lib/hooks";
import { needsName } from "@/lib/items";
import type { Item } from "@/lib/types";
import { Button, ErrorText, Field, inputClass } from "./ui";

export function ProductName({ item, onChange }: { item: Item; onChange: (item: Item) => void }) {
  const { busy, error, run } = useAction();
  const [name, setName] = useState("");
  const product_name = name.trim();

  return (
    <form
      className="grid max-w-sm gap-4 pt-6"
      onSubmit={(event) => {
        event.preventDefault();
        void run(async () =>
          onChange(await api<Item>(`/items/${item.id}/research`, "POST", { product_name })),
        );
      }}
    >
      <p>
        {needsName(item)
          ? "Couldn’t identify this box. What’s the product?"
          : "Don’t want to wait? Type the product yourself."}
      </p>
      <Field label="Product name">
        <input
          className={inputClass}
          maxLength={200}
          placeholder="For example: Sony WH-1000XM4"
          value={name}
          onChange={(event) => setName(event.target.value)}
        />
      </Field>
      <Button type="submit" disabled={busy || !product_name}>
        {busy ? "Starting…" : "Find price"}
      </Button>
      <ErrorText>{error}</ErrorText>
    </form>
  );
}
