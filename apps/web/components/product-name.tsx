"use client";

import Image from "next/image";
import { useState } from "react";
import { api } from "@/lib/api";
import { useAction } from "@/lib/hooks";
import { needsName } from "@/lib/items";
import type { Item, ItemProps } from "@/lib/types";
import { Button, ErrorText, Field, Form, inputClass } from "./ui";

export function NameForm({
  label = "Product name",
  button,
  busy = false,
  onSubmit,
}: {
  label?: string;
  button: string;
  busy?: boolean;
  onSubmit: (name: string) => unknown;
}) {
  const [text, setText] = useState("");
  const name = text.trim();
  return (
    <Form className="grid gap-4" onSubmit={() => onSubmit(name)}>
      <Field label={label}>
        <input
          className={inputClass}
          maxLength={200}
          placeholder="For example: HP 653957-001 drive"
          value={text}
          onChange={(event) => setText(event.target.value)}
        />
      </Field>
      <Button type="submit" disabled={busy || !name}>
        {button}
      </Button>
    </Form>
  );
}

export function ProductName({ item, onChange }: ItemProps) {
  const { busy, error, run } = useAction();

  const findPrice = (product_name: string) =>
    run(async () => onChange(await api<Item>(`/items/${item.id}/research`, "POST", { product_name })));

  return (
    <div className="grid max-w-sm gap-4 pt-6">
      <p>
        {needsName(item)
          ? "Couldn’t identify this box. What’s the product?"
          : "Don’t want to wait? Type the product yourself."}
      </p>
      {Array.from({ length: needsName(item) ? (item.label_count ?? 0) : 0 }, (_, number) => (
        <Image
          key={number}
          src={`/api/items/${item.id}/labels/${number}`}
          alt="Label"
          width={384}
          height={384}
          unoptimized
          className="h-auto w-full rounded-lg bg-fill"
        />
      ))}
      <NameForm button={busy ? "Starting…" : "Find price"} busy={busy} onSubmit={findPrice} />
      <ErrorText>{error}</ErrorText>
    </div>
  );
}
