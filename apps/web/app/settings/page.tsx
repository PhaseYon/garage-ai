"use client";

import { type FormEvent, useState } from "react";
import { Button, Content, Dock, ErrorText, Field, inputClass, StatusText } from "@/components/ui";
import { api } from "@/lib/api";
import { useAction, useApi } from "@/lib/hooks";
import type { Preferences } from "@/lib/types";

export default function SettingsPage() {
  const { data, error, update } = useApi<Preferences>("/preferences");
  const saving = useAction();
  const [saved, setSaved] = useState(false);

  const save = (event: FormEvent<HTMLFormElement>) => {
    event.preventDefault();
    const values = Object.fromEntries(new FormData(event.currentTarget));
    setSaved(false);
    void saving.run(async () => {
      update(await api<Preferences>("/preferences", "PUT", values));
      setSaved(true);
    });
  };

  return (
    <>
      <Content>
        <ErrorText>{error}</ErrorText>
        {data ? (
          <form id="settings" className="max-w-sm" onSubmit={save} onChange={() => setSaved(false)}>
            <Field
              label="Default discount (%)"
              hint="How far below the market price to list. You can change it per item."
            >
              <input
                name="discount_percent"
                inputMode="numeric"
                required
                className={`${inputClass} text-2xl font-light`}
                defaultValue={data.discount_percent}
              />
            </Field>
          </form>
        ) : (
          !error && <StatusText>Loading…</StatusText>
        )}
      </Content>
      {data ? (
        <Dock note={<ErrorText>{saving.error}</ErrorText>}>
          <Button variant="dot" type="submit" form="settings" disabled={saving.busy || saved}>
            {saving.busy ? "Saving…" : saved ? "Saved" : "Save"}
          </Button>
        </Dock>
      ) : (
        <Dock />
      )}
    </>
  );
}
