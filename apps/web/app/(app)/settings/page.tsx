"use client";

import { useState } from "react";
import { AccountButton } from "@/components/account-button";
import { People } from "@/components/people";
import { Button, Content, Dock, ErrorText, Field, Form, inputClass, Loading } from "@/components/ui";
import { api } from "@/lib/api";
import { useAction, useApi } from "@/lib/hooks";
import { LOCAL } from "@/lib/auth";
import type { Member, Preferences } from "@/lib/types";

export default function SettingsPage() {
  const { data, error, update } = useApi<Preferences>("/preferences");
  const { data: me } = useApi<Member>("/me");
  const saving = useAction();
  const [saved, setSaved] = useState(false);

  const save = (form: HTMLFormElement) =>
    saving.run(async () => {
      const values = Object.fromEntries(new FormData(form));
      update(await api<Preferences>("/preferences", "PUT", values));
      setSaved(true);
    });

  return (
    <>
      <Content>
        <Loading error={error} done={!!data} />
        {data && (
          <Form id="settings" className="max-w-sm" onSubmit={save} onChange={() => setSaved(false)}>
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
          </Form>
        )}
        {!LOCAL && me?.role === "admin" && <People />}
        {!LOCAL && <AccountButton />}
      </Content>
      {data && (
        <Dock note={<ErrorText>{saving.error}</ErrorText>}>
          <Button variant="main" type="submit" form="settings" disabled={saving.busy || saved}>
            {saving.busy ? "Saving…" : saved ? "Saved" : "Save"}
          </Button>
        </Dock>
      )}
    </>
  );
}
