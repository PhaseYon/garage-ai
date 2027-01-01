"use client";

import { useState } from "react";
import { useApi } from "@/lib/cache";
import { useSettled } from "@/lib/hooks";
import type { Category, CategoryDetails } from "@/lib/types";
import { ErrorText, Field, inputClass, StatusText } from "./ui";

export const useCategory = (id: string) =>
  useApi<CategoryDetails>(id && `/categories/${encodeURIComponent(id)}`);

export function CategoryField({
  value,
  autoFocus,
  onChange,
}: {
  value: string;
  autoFocus: boolean;
  onChange: (id: string) => void;
}) {
  const [query, setQuery] = useState<string>();
  const search = useSettled(query?.trim() ?? "");
  const { data: results, error } = useApi<Category[]>(
    search && `/categories?q=${encodeURIComponent(search)}`,
  );
  const [shown, setShown] = useState<Category[]>([]);
  if (results && results !== shown) setShown(results);
  const { data: chosen } = useCategory(value);
  const isSearching = query !== undefined && search !== "";

  const pick = (category: Category) => {
    onChange(category.id);
    setQuery(undefined);
  };

  return (
    <div
      className="grid gap-2"
      onBlur={({ currentTarget, relatedTarget }) => {
        if (value && !currentTarget.contains(relatedTarget)) setQuery(undefined);
      }}
    >
      <Field label="Category" hint={query === undefined && chosen?.path}>
        <input
          className={inputClass}
          autoFocus={autoFocus}
          autoComplete="off"
          maxLength={100}
          placeholder="Search, for example: hard drive"
          value={query ?? chosen?.path.split(" > ").at(-1) ?? ""}
          onFocus={({ target }) => target.select()}
          onChange={({ target }) => setQuery(target.value)}
          onKeyDown={(event) => {
            if (event.key === "Escape") setQuery(undefined);
            if (event.key !== "Enter" || query === undefined) return;
            event.preventDefault();
            if (search === query.trim() && results?.[0]) pick(results[0]);
          }}
        />
      </Field>
      <ErrorText>{isSearching && error}</ErrorText>
      <StatusText>
        {isSearching &&
          results?.length === 0 &&
          "No match. Try a plain, whole word, like “toaster”."}
      </StatusText>
      {isSearching && shown.length > 0 && (
        <ul
          className="max-h-72 overflow-y-auto rounded-2xl bg-fill p-2"
          onMouseDown={(event) => event.preventDefault()}
        >
          {shown.map((category) => (
            <li key={category.id}>
              <button
                type="button"
                className="min-h-12 w-full cursor-pointer rounded-xl px-3 py-2 text-left hover:bg-white"
                onClick={() => pick(category)}
              >
                {category.path}
              </button>
            </li>
          ))}
        </ul>
      )}
    </div>
  );
}
