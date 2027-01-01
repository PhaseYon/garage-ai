"use client";

import Image from "next/image";
import Link from "next/link";
import { type ReactNode, useState } from "react";
import { api } from "@/lib/api";
import { useAction } from "@/lib/hooks";
import { boxPage, isResearching, needsName } from "@/lib/items";
import { saveItems } from "@/lib/moves";
import type { FullItem } from "@/lib/types";
import { NewLabelsLink } from "./start-over";
import { Button, buttonClass, cardClass, ErrorText, Field, Form, inputClass } from "./ui";

export function NameForm({
  label = "Product name",
  button,
  busy = false,
  onSubmit,
  children,
}: {
  label?: string;
  button: string;
  busy?: boolean;
  onSubmit: (name: string) => unknown;
  children?: ReactNode;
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
      <div className="flex flex-wrap gap-3">
        <Button variant="action" type="submit" disabled={busy || !name}>
          {button}
        </Button>
        {children}
      </div>
    </Form>
  );
}

export function ProductName({ item }: { item: FullItem }) {
  const { busy, error, run } = useAction();
  const [labels] = useState(item.labels);

  const findPrice = (product_name: string) =>
    run(async () =>
      saveItems([await api<FullItem>(`/items/${item.id}/research`, "POST", { product_name })]),
    );

  return (
    <section
      className={`${cardClass} grid max-w-4xl items-center gap-x-8 gap-y-4 md:grid-flow-col md:justify-start`}
    >
      {needsName(item) && labels[0] && (
        <a href={labels[0]} target="_blank" rel="noopener noreferrer">
          <Image
            src={labels[0]}
            alt="The label"
            width={384}
            height={384}
            unoptimized
            className="h-auto max-h-[32dvh] w-auto max-w-full rounded-2xl md:max-h-96"
          />
        </a>
      )}
      <div className="grid gap-4 md:w-96">
        <h2>{needsName(item) ? "What’s in this box?" : "Know what it is?"}</h2>
        <p className="text-soft">
          {needsName(item)
            ? "The label didn’t say. Photograph it again, or type the name or part number."
            : "Type the name or part number, and the app finds the price again."}
        </p>
        {!isResearching(item) && (
          <div>
            <NewLabelsLink item={item} />
          </div>
        )}
        <NameForm button={busy ? "Starting…" : "Find price"} busy={busy} onSubmit={findPrice}>
          <Link href={boxPage(item.id, "")} className={buttonClass("plain")}>
            Fill it in myself
          </Link>
        </NameForm>
        <ErrorText>{error}</ErrorText>
      </div>
    </section>
  );
}
