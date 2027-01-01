"use client";

import { useRouter } from "next/navigation";
import { useAction, useBrowserCheck, useGoBack } from "@/lib/hooks";
import { boxNames, boxPage, finishStep, isUnfinished, itemName, PHOTO } from "@/lib/items";
import { saveItem } from "@/lib/moves";
import { createStore, useStore } from "@/lib/store";
import { toast } from "@/lib/toasts";
import type { FullItem, Item } from "@/lib/types";
import { CategoryField } from "./category-field";
import { ConditionOptions } from "./condition-options";
import { ItemPhotos, LabelPhotos } from "./item-photos";
import { SpecificsFields } from "./specifics-fields";
import { StartOver } from "./start-over";
import { BottomBar, Button, cardClass, DETAIL_LIMIT, Field, Form, inputClass } from "./ui";

const TITLE_LIMIT = 80;

type FieldName =
  | "title"
  | "description"
  | "category_id"
  | "brand"
  | "item_type"
  | "condition"
  | "weight_pounds"
  | "length_inches"
  | "width_inches"
  | "height_inches"
  | "market_price"
  | "discount_percent"
  | "final_price"
  | `C:${string}`;
type Draft = Partial<Record<FieldName, string>>;

const MISSING_FIELDS: Record<string, FieldName> = {
  price: "final_price",
  title: "title",
  category: "category_id",
  brand: "brand",
  type: "item_type",
  weight: "weight_pounds",
};

const SIDES: [FieldName, string][] = [
  ["length_inches", "Length (in)"],
  ["width_inches", "Width (in)"],
  ["height_inches", "Height (in)"],
];

const SIZES: FieldName[] = ["weight_pounds", ...SIDES.map(([name]) => name)];

const UNCHANGED: Draft = {};
const drafts = createStore<Record<string, Draft>>({});

const keepDraft = (id: string, draft: Draft) => drafts.set({ ...drafts.get(), [id]: draft });

const isSpecific = (name: FieldName): name is `C:${string}` => name.startsWith("C:");

export type ItemDraft = ReturnType<typeof useItemDraft>;

function useItemDraft(item: FullItem, focus: string) {
  const draft = useStore(drafts, (all) => all[item.id] ?? UNCHANGED);
  const focused = focus || item.missing.find((name) => name !== PHOTO);

  const saved = (name: FieldName) => {
    const value = String((isSpecific(name) ? item.specifics[name.slice(2)] : item[name]) ?? "");
    return value && SIZES.includes(name) ? String(Number(value)) : value;
  };
  const value = (name: FieldName) => draft[name] ?? saved(name);
  const set = (name: FieldName, next: string) =>
    keepDraft(item.id, { ...drafts.get()[item.id], [name]: next });
  const isFocused = (name: FieldName) =>
    !!focused && name === (MISSING_FIELDS[focused] ?? `C:${focused}`);
  const control = (name: FieldName) => ({
    className: inputClass,
    autoFocus: isFocused(name),
    value: value(name),
    onChange: (event: { target: { value: string } }) => set(name, event.target.value),
  });

  const entries = (names: FieldName[], start = 0) =>
    Object.fromEntries(names.map((name) => [name.slice(start), value(name).trim() || null]));

  const save = async () => {
    const changed = (Object.keys(draft) as FieldName[]).filter(
      (name) => value(name) !== saved(name),
    );
    if (changed.length) {
      const { status } = await saveItem(item.id, {
        ...entries(changed.filter((name) => !isSpecific(name))),
        specifics: entries(changed.filter(isSpecific), 2),
      });
      const isNowReady = item.status === "scanned" && status === "ready";
      toast({ text: `${boxNames([item])} ${isNowReady ? "is ready to export" : "saved"}` });
    }
    keepDraft(item.id, UNCHANGED);
  };

  return { filled: Object.keys(item.specifics), value, set, control, isFocused, save };
}

function Fields({ draft }: { draft: ItemDraft }) {
  const { control, value, set, isFocused } = draft;
  const category = value("category_id");
  return (
    <>
      <div className={`${cardClass} grid gap-6`}>
        <Field label="Your own price ($)" hint="Optional. It replaces the two below.">
          <input inputMode="decimal" {...control("final_price")} />
        </Field>
        <div className="grid grid-cols-2 gap-6">
          <Field label="Market price ($)">
            <input inputMode="decimal" {...control("market_price")} />
          </Field>
          <Field label="Discount (%)" hint="Empty uses your garage’s.">
            <input inputMode="numeric" {...control("discount_percent")} />
          </Field>
        </div>
      </div>
      <Field label="Title" hint={`${value("title").length}/${TITLE_LIMIT}`}>
        <textarea
          rows={2}
          maxLength={TITLE_LIMIT}
          {...control("title")}
          onChange={({ target }) => set("title", target.value.replaceAll("\n", " "))}
        />
      </Field>
      <Field label="Description">
        <textarea rows={6} {...control("description")} />
      </Field>
      <CategoryField
        value={category}
        autoFocus={isFocused("category_id")}
        onChange={(id) => set("category_id", id)}
      />
      <div className="grid grid-cols-2 gap-6">
        <Field label="Brand">
          <input maxLength={DETAIL_LIMIT} {...control("brand")} />
        </Field>
        <Field label="Type">
          <input maxLength={DETAIL_LIMIT} {...control("item_type")} />
        </Field>
      </div>
      {category && <SpecificsFields key={category} draft={draft} categoryId={category} />}
      <Field label="Condition">
        <select {...control("condition")}>
          <ConditionOptions />
        </select>
      </Field>
      <Field label="Packed weight (pounds)" hint="Used to estimate what shipping costs you.">
        <input inputMode="decimal" {...control("weight_pounds")} />
      </Field>
      <div className="grid grid-cols-3 gap-6">
        {SIDES.map(([name, label]) => (
          <Field key={name} label={label}>
            <input inputMode="decimal" {...control(name)} />
          </Field>
        ))}
      </div>
    </>
  );
}

function nextUnfinished(item: Item, items: Item[] = []): Item | undefined {
  const unfinished = items.filter((other) => other.id === item.id || isUnfinished(other));
  const place = unfinished.findIndex(({ id }) => id === item.id);
  const next = unfinished[(place + 1) % unfinished.length];
  return next?.id === item.id ? undefined : next;
}

export function ItemEditor({
  item,
  items,
  focus,
}: {
  item: FullItem;
  items?: Item[];
  focus: string;
}) {
  const draft = useItemDraft(item, focus);
  const { busy, error, run } = useAction();
  const router = useRouter();
  const goBack = useGoBack();
  const isWide = useBrowserCheck(() => matchMedia("(width >= 64rem)").matches);
  const next = item.status === "scanned" ? nextUnfinished(item, items) : undefined;

  const leave = () => goBack(boxPage(item.id));
  const save = (then: () => void) =>
    run(async () => {
      await draft.save();
      then();
    });
  const cancel = () => {
    keepDraft(item.id, UNCHANGED);
    leave();
  };

  return (
    <div className="flex flex-col gap-6 px-5 pt-4 pb-28 md:px-0 md:pb-0">
      <div>
        <h1 className="md:text-3xl/10">Edit {boxNames([item]).toLowerCase()}</h1>
        <p className="text-soft wrap-anywhere">{itemName(item)}</p>
      </div>
      <div className="grid flex-1 grid-cols-1 items-start gap-x-16 gap-y-4 lg:grid-cols-2">
        <Form className="lg:order-last" onSubmit={() => save(leave)}>
          <fieldset disabled={busy} className="grid min-w-0 grid-cols-1 gap-8">
            <Fields draft={draft} />
            <button type="submit" hidden />
          </fieldset>
        </Form>
        <div className="grid grid-cols-1 gap-3 max-lg:order-first lg:sticky lg:top-8">
          <ItemPhotos item={item} canEdit />
          <LabelPhotos labels={item.labels} startsOpen={isWide} />
          <div className="flex flex-wrap gap-3">
            <StartOver item={item} isEditing />
          </div>
        </div>
      </div>
      <BottomBar
        error={error}
        className="md:sticky md:bottom-0 md:border-t md:border-fill md:px-0 md:py-4"
      >
        <Button disabled={busy} onClick={cancel}>
          Cancel
        </Button>
        {next && (
          <Button
            disabled={busy}
            onClick={() => save(() => router.replace(finishStep(next).href))}
          >
            Save, next box
          </Button>
        )}
        <Button variant="action" disabled={busy} onClick={() => save(leave)}>
          {busy ? "Saving…" : "Save"}
        </Button>
      </BottomBar>
    </div>
  );
}
