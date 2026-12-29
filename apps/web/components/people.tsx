"use client";

import { api } from "@/lib/api";
import { useAction, useApi } from "@/lib/hooks";
import type { Member, Role } from "@/lib/types";
import { Button, ErrorText, Field, Form, inputClass } from "./ui";

const ROLES: Record<Role, string> = {
  viewer: "Can look",
  editor: "Can look and change",
  admin: "Admin",
};

function RoleSelect({ label, ...props }: React.ComponentProps<"select"> & { label: string }) {
  return (
    <select aria-label={label} className={inputClass} {...props}>
      {Object.entries(ROLES).map(([role, name]) => (
        <option key={role} value={role}>
          {name}
        </option>
      ))}
    </select>
  );
}

export function People() {
  const { data: people, reload } = useApi<Member[]>("/members");
  const { busy, error, run } = useAction();

  const save = (member: object) =>
    run(async () => {
      await api("/members", "PUT", member);
      await reload();
    });

  const remove = (email: string) =>
    run(async () => {
      await api(`/members/${encodeURIComponent(email)}`, "DELETE");
      await reload();
    });

  return (
    <section className="grid max-w-xl gap-4">
      <h2>People</h2>
      <p className="text-soft">Invite them in Clerk first, then add the same email here.</p>
      <ul className="grid gap-4">
        {people?.map(({ email, role }) => (
          <li key={email} className="grid items-center gap-x-6 md:grid-cols-[1fr_12rem_auto]">
            <span className="wrap-anywhere">{email}</span>
            <RoleSelect
              label={`Access for ${email}`}
              value={role}
              disabled={busy}
              onChange={({ target }) => save({ email, role: target.value })}
            />
            <Button variant="plain" disabled={busy} onClick={() => remove(email)}>
              Remove
            </Button>
          </li>
        ))}
      </ul>
      <Form
        className="grid items-end gap-6 md:grid-cols-[1fr_12rem_auto]"
        onSubmit={(form) =>
          save(Object.fromEntries(new FormData(form))).then(() => form.reset())
        }
      >
        <Field label="Email">
          <input name="email" type="email" required className={inputClass} />
        </Field>
        <RoleSelect label="Access" name="role" defaultValue="viewer" />
        <Button type="submit" disabled={busy}>
          Add
        </Button>
      </Form>
      <ErrorText>{error}</ErrorText>
    </section>
  );
}
