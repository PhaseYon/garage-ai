"use client";

import { useApi } from "@/lib/hooks";
import type { CategoryRules } from "@/lib/types";
import type { ItemDraft } from "./item-form";
import { DETAIL_LIMIT, ErrorText, Field } from "./ui";

export function SpecificsFields({ draft, categoryId }: { draft: ItemDraft; categoryId: string }) {
  const { data: rules, error } = useApi<CategoryRules>(`/categories/${categoryId}/fields`);
  if (error) return <ErrorText>{error}</ErrorText>;
  if (!rules) return null;
  const names = new Set([...rules.required, ...draft.filled.filter((name) => rules.suggestions[name])]);
  return [...names].map((name) => (
    <Field key={name} label={name} hint={rules.required.includes(name) && "eBay requires this."}>
      <input maxLength={DETAIL_LIMIT} list={`values-${name}`} {...draft.control(`C:${name}`)} />
      <datalist id={`values-${name}`}>
        {rules.suggestions[name]?.map((value) => <option key={value} value={value} />)}
      </datalist>
    </Field>
  ));
}
