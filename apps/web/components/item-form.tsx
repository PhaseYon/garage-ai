"use client";

import { useState } from "react";
import { api } from "@/lib/api";
import { useAction } from "@/lib/hooks";
import { isEditable } from "@/lib/items";
import type { Item } from "@/lib/types";
import { CategoryField } from "./category-field";
import { ConditionOptions } from "./condition-options";
import { Field, inputClass } from "./ui";

const TITLE_LIMIT = 80;

const FIELDS = [
  "title",
  "description",
  "category_id",
  "condition",
  "market_price",
  "discount_percent",
  "final_price",
] as const;

type FieldName = (typeof FIELDS)[number];
type Draft = Partial<Record<FieldName, string>>;

export type ItemDraft = ReturnType<typeof useItemDraft>;

export function useItemDraft(item: Item, onChange: (item: Item) => void) {
  const [draft, setDraft] = useState<Draft>({});
  const { busy, error, run } = useAction();

  const saved = (name: FieldName) => String(item[name] ?? "");
  const value = (name: FieldName) => draft[name] ?? saved(name);
  const set = (name: FieldName, next: string) =>
    setDraft((current) => ({ ...current, [name]: next }));
  const control = (name: FieldName) => ({
    className: inputClass,
    value: value(name),
    onChange: (event: { target: { value: string } }) => set(name, event.target.value),
  });

  const changed = FIELDS.filter((name) => value(name) !== saved(name));

  const save = async () => {
    if (changed.length) {
      const changes = Object.fromEntries(changed.map((name) => [name, value(name).trim() || null]));
      onChange(await api<Item>(`/items/${item.id}`, "PATCH", changes));
    }
    setDraft((current) =>
      Object.fromEntries(
        Object.entries(current).filter(([name, text]) => text !== draft[name as FieldName]),
      ),
    );
  };

  const approve = async () => {
    await save();
    const [approved] = await api<Item[]>("/items/approve", "POST", { ids: [item.id] });
    if (approved) onChange(approved);
  };

  return {
    busy,
    error,
    value,
    set,
    control,
    changed: changed.length > 0,
    save: () => run(save),
    approve: () => run(approve),
  };
}

export function OwnPrice({ item, draft }: { item: Item; draft: ItemDraft }) {
  return (
    <Field
      label="Your own price ($)"
      hint={isEditable(item) && "Optional. Type a price here to set it yourself."}
    >
      <input
        form="item"
        inputMode="decimal"
        disabled={!isEditable(item)}
        {...draft.control("final_price")}
      />
    </Field>
  );
}

export function ItemForm({ item, draft }: { item: Item; draft: ItemDraft }) {
  const { control, value, set } = draft;
  return (
    <form
      id="item"
      className="lg:col-start-2 lg:row-span-3"
      onSubmit={(event) => {
        event.preventDefault();
        void draft.save();
      }}
    >
      <fieldset disabled={!isEditable(item)} className="grid min-w-0 grid-cols-1 gap-8">
        <div className="grid grid-cols-2 gap-6">
          <Field label="Market price ($)">
            <input inputMode="decimal" {...control("market_price")} />
          </Field>
          <Field label="Discount (%)" hint="Empty uses your default.">
            <input inputMode="numeric" {...control("discount_percent")} />
          </Field>
        </div>
        <Field label="Title" hint={`${value("title").length}/${TITLE_LIMIT}`}>
          <input maxLength={TITLE_LIMIT} {...control("title")} />
        </Field>
        <Field label="Description">
          <textarea rows={6} {...control("description")} />
        </Field>
        <CategoryField value={value("category_id")} onChange={(id) => set("category_id", id)} />
        <Field
          label="Condition"
          hint={
            ["open_box", "for_parts"].includes(value("condition")) &&
            "eBay's file only takes New or Used, so set this one in eBay Drafts."
          }
        >
          <select {...control("condition")}>
            <ConditionOptions />
          </select>
        </Field>
        <button type="submit" hidden />
      </fieldset>
    </form>
  );
}
