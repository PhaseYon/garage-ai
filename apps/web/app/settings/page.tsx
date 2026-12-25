"use client";

import { type FormEvent, useState } from "react";
import { Button, Card, ErrorText, Field, inputClass, StatusText } from "@/components/ui";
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
      <h1 className="text-2xl font-semibold">Settings</h1>
      <ErrorText>{error}</ErrorText>
      {data && (
        <Card>
          <form className="grid gap-4" onSubmit={save} onChange={() => setSaved(false)}>
            <Field
              label="Default discount (%)"
              hint="How far below the market price to list. You can change it per item."
            >
              <input
                name="discount_percent"
                inputMode="numeric"
                required
                className={inputClass}
                defaultValue={data.discount_percent}
              />
            </Field>
            <Field label="Shipping label cost ($)" hint="Used to work out what you'd make.">
              <input
                name="label_cost"
                inputMode="decimal"
                required
                className={inputClass}
                defaultValue={data.label_cost}
              />
            </Field>
            <Button type="submit" variant="primary" disabled={saving.busy}>
              Save
            </Button>
            <StatusText>{saved && "Saved."}</StatusText>
            <ErrorText>{saving.error}</ErrorText>
          </form>
        </Card>
      )}
    </>
  );
}
