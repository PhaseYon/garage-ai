"use client";

import { useEffect, useState } from "react";
import { api, errorMessage } from "@/lib/api";
import type { Category } from "@/lib/types";
import { ErrorText, Field, inputClass, StatusText } from "./ui";

const DEBOUNCE_MS = 300;

export function CategoryField({
  value,
  onChange,
}: {
  value: string;
  onChange: (id: string) => void;
}) {
  const [query, setQuery] = useState("");
  const [results, setResults] = useState<Category[]>();
  const [error, setError] = useState<string>();
  const search = query.trim() || value;
  const path = !query && results?.find((category) => category.id === value)?.path;

  useEffect(() => {
    if (!search) return;
    let outdated = false;
    const timer = setTimeout(async () => {
      try {
        const found = await api<Category[]>(`/categories?q=${encodeURIComponent(search)}`);
        if (!outdated) setResults(found);
      } catch (caught) {
        if (!outdated) setError(errorMessage(caught));
      }
    }, DEBOUNCE_MS);
    return () => {
      outdated = true;
      clearTimeout(timer);
    };
  }, [search]);

  const type = (text: string) => {
    const isId = /^\d*$/.test(text);
    setQuery(isId ? "" : text);
    setResults(undefined);
    setError(undefined);
    if (isId) onChange(text);
  };

  return (
    <div className="grid gap-2">
      <Field label="Category" hint={path}>
        <input
          className={inputClass}
          autoComplete="off"
          maxLength={query ? 100 : 16}
          placeholder="Search, or type an eBay category ID"
          value={query || value}
          onChange={(event) => type(event.target.value)}
        />
      </Field>
      <ErrorText>{error}</ErrorText>
      <StatusText>
        {search &&
          results?.length === 0 &&
          (query
            ? "No match. Try a plain, whole word, like “toaster”."
            : "eBay has no category with this ID.")}
      </StatusText>
      {query && !!results?.length && (
        <ul className="max-h-72 overflow-y-auto rounded-lg bg-fill">
          {results.map((category) => (
            <li key={category.id}>
              <button
                type="button"
                className="min-h-12 w-full cursor-pointer px-4 py-2 text-left"
                onClick={() => type(category.id)}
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
