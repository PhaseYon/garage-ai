"use client";

import { useState } from "react";
import { api } from "@/lib/api";
import { useAction } from "@/lib/hooks";
import type { Item, ItemProps } from "@/lib/types";
import { CategoryField } from "./category-field";
import { ConditionOptions } from "./condition-options";
import { Field, Form, inputClass } from "./ui";

const TITLE_LIMIT = 80;
const DETAIL_LIMIT = 65;

const FIELDS = [
  "title",
  "description",
  "category_id",
  "brand",
  "item_type",
  "condition",
  "market_price",
  "discount_percent",
  "final_price",
] as const;

type FieldName = (typeof FIELDS)[number];
type Draft = Partial<Record<FieldName, string>>;

export type ItemDraft = ReturnType<typeof useItemDraft>;

export function useItemDraft({ item, onChange }: ItemProps) {
  const [editing, setEditing] = useState(false);
  const [draft, setDraft] = useState<Draft>({});
  const { busy, error, run, clearError } = useAction();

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

  const stop = () => {
    setEditing(false);
    setDraft({});
    clearError();
  };

  const save = async () => {
    if (changed.length) {
      const changes = Object.fromEntries(changed.map((name) => [name, value(name).trim() || null]));
      onChange(await api<Item>(`/items/${item.id}`, "PATCH", changes));
    }
    stop();
  };

  return {
    busy,
    error,
    value,
    set,
    control,
    editing,
    edit: () => setEditing(true),
    cancel: stop,
    save: () => run(save),
  };
}

export function ItemForm({ draft }: { draft: ItemDraft }) {
  const { control, value, set } = draft;
  return (
    <Form id="item" className="lg:col-start-2 lg:row-span-2" onSubmit={draft.save}>
      <fieldset disabled={draft.busy} className="grid min-w-0 grid-cols-1 gap-8">
        <Field label="Your own price ($)" hint="Optional. Overrides the two below.">
          <input inputMode="decimal" {...control("final_price")} />
        </Field>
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
        <div className="grid grid-cols-2 gap-6">
          <Field label="Brand">
            <input maxLength={DETAIL_LIMIT} {...control("brand")} />
          </Field>
          <Field label="Type">
            <input maxLength={DETAIL_LIMIT} {...control("item_type")} />
          </Field>
        </div>
        <Field label="Condition">
          <select {...control("condition")}>
            <ConditionOptions />
          </select>
        </Field>
        <button type="submit" hidden />
      </fieldset>
    </Form>
  );
}
