"use client";

import { useState } from "react";
import { api } from "@/lib/api";
import { useAction } from "@/lib/hooks";
import { CONDITION_LABELS, isApprovable, isEditable, missingForApproval } from "@/lib/items";
import type { Item } from "@/lib/types";
import { CategoryField } from "./category-field";
import { Price } from "./item-summary";
import { ActionBar, Button, Card, ErrorText, Field, inputClass } from "./ui";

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

export function ItemForm({ item, onChange }: { item: Item; onChange: (item: Item) => void }) {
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
  const missing = missingForApproval(item);

  const save = async () => {
    if (!changed.length) return;
    const changes = Object.fromEntries(changed.map((name) => [name, value(name).trim() || null]));
    onChange(await api<Item>(`/items/${item.id}`, "PATCH", changes));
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

  return (
    <form
      className="grid gap-4"
      onSubmit={(event) => {
        event.preventDefault();
        void run(save);
      }}
    >
      <fieldset disabled={!isEditable(item)} className="grid min-w-0 grid-cols-1 gap-4">
        <Card title="Price">
          <p>
            <Price item={item} />
            {changed.length > 0 && (
              <span className="block text-sm text-muted">Save to update the price.</span>
            )}
          </p>
          <div className="grid grid-cols-2 gap-4">
            <Field label="Market price ($)">
              <input inputMode="decimal" {...control("market_price")} />
            </Field>
            <Field label="Discount (%)" hint="Empty uses your default.">
              <input inputMode="numeric" {...control("discount_percent")} />
            </Field>
          </div>
          <Field label="Your own price ($)" hint="Optional. Replaces the calculated price.">
            <input inputMode="decimal" {...control("final_price")} />
          </Field>
        </Card>
        <Card title="Listing">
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
              {Object.entries(CONDITION_LABELS).map(([condition, label]) => (
                <option key={condition} value={condition}>
                  {label}
                </option>
              ))}
            </select>
          </Field>
        </Card>
      </fieldset>
      {isEditable(item) && (
        <ActionBar>
          <ErrorText>{error}</ErrorText>
          {missing && !changed.length && (
            <p className="text-sm text-muted">Needs {missing} before you can approve it.</p>
          )}
          <div className="flex gap-2 *:flex-1">
            <Button type="submit" disabled={busy || !changed.length}>
              Save changes
            </Button>
            {isApprovable(item) && (
              <Button
                variant="primary"
                disabled={busy || (!!missing && !changed.length)}
                onClick={() => run(approve)}
              >
                {changed.length ? "Save and approve" : "Approve"}
              </Button>
            )}
          </div>
        </ActionBar>
      )}
    </form>
  );
}
