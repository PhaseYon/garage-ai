"use client";

import { type ComponentProps, useState } from "react";
import { api } from "@/lib/api";
import { reload, useApi } from "@/lib/cache";
import { showDay } from "@/lib/format";
import { startOver } from "@/lib/garage";
import { useAction } from "@/lib/hooks";
import { ME, useMe } from "@/lib/me";
import { ask } from "@/lib/questions";
import { attempt, toast } from "@/lib/toasts";
import type { Invited, Member, Role } from "@/lib/types";
import {
  Button,
  cardClass,
  ErrorText,
  Field,
  Form,
  inputClass,
  LoadingRows,
  Menu,
  menuItemClass,
  PillSelect,
} from "./ui";

const MEMBERS = "/members";

const ROLES: Record<Role, { name: string; can: string }> = {
  viewer: { name: "Can look", can: "Sees every box and price, and changes nothing." },
  editor: { name: "Can change", can: "Also scans, edits, and marks boxes sold and shipped." },
  admin: { name: "Owner", can: "Also exports to eBay, invites people and changes these settings." },
};

export const showInvite = (email: string, { emailed }: Invited) =>
  toast(
    emailed
      ? { text: `Invite emailed to ${email}` }
      : { text: `${email} was added, but the invite email didn’t go out.`, isError: true },
  );

const RoleSelect = (props: ComponentProps<"select">) => (
  <PillSelect {...props}>
    {Object.entries(ROLES).map(([role, { name }]) => (
      <option key={role} value={role}>
        {name}
      </option>
    ))}
  </PillSelect>
);

export function People() {
  const { me, garage } = useMe();
  const { data: people, error: loadError } = useApi<Member[]>(MEMBERS);
  const [newRole, setNewRole] = useState<Role>("viewer");
  const { busy, error, run } = useAction();
  const isMe = (email: string) => email === me?.email;
  const act = (work: () => Promise<unknown>) => void run(() => attempt(work));

  const save = async (email: string, role: Role, invite = false) => {
    const invited = await api<Invited>(MEMBERS, "PUT", { email, role, invite });
    if (invite) showInvite(email, invited);
    await Promise.all([reload(MEMBERS), isMe(email) && reload(ME)]);
  };

  const sendInvite = (form: HTMLFormElement) =>
    run(async () => {
      const email = String(new FormData(form).get("email")).trim().toLowerCase();
      if (people?.some((person) => person.email === email)) {
        throw new Error(`${email} is already in this garage. Change what they can do above.`);
      }
      await save(email, newRole, true);
      form.reset();
    });

  const changeRole = async (email: string, role: Role) => {
    const sure =
      !isMe(email) ||
      (await ask({
        title: "Stop being an owner?",
        text: "Only another owner can make you one again.",
        yes: "Stop",
      }));
    if (sure) await save(email, role);
  };

  const remove = async (email: string) => {
    const sure = await ask({
      title: isMe(email) ? `Leave ${garage?.name}?` : `Remove ${email}?`,
      text: isMe(email)
        ? "You won’t see its boxes any more. Another owner can invite you back."
        : "They won’t see this garage any more. The boxes they scanned stay here.",
      yes: isMe(email) ? "Leave" : "Remove",
    });
    if (!sure) return;
    await api(`${MEMBERS}/${encodeURIComponent(email)}`, "DELETE");
    if (isMe(email)) startOver();
    else await reload(MEMBERS);
  };

  return (
    <section id="people" className="grid max-w-2xl scroll-mt-4 gap-5">
      <h2>People</h2>
      {!people && <LoadingRows error={loadError} />}
      <ul className="grid gap-2">
        {people?.map(({ email, role, joined_at }) => (
          <li
            key={email}
            className="flex flex-wrap items-center gap-x-2 gap-y-1 border-b border-fill py-3"
          >
            <span className="min-w-0 grow max-md:basis-full">
              <span className="block wrap-anywhere">
                {email}
                {isMe(email) && " (you)"}
              </span>
              <span className="text-soft">
                {joined_at ? `Joined ${showDay(joined_at)}` : "Hasn’t joined yet"}
              </span>
            </span>
            <RoleSelect
              aria-label={`What ${email} can do`}
              value={role}
              disabled={busy}
              onChange={({ target }) => act(() => changeRole(email, target.value as Role))}
            />
            <Menu label={`More for ${email}`} title={email} className="-mr-3">
              {!joined_at && (
                <button
                  type="button"
                  className={menuItemClass}
                  onClick={() => act(() => save(email, role, true))}
                >
                  Send the invite again
                </button>
              )}
              <button
                type="button"
                className={menuItemClass}
                onClick={() => act(() => remove(email))}
              >
                {isMe(email) ? "Leave this garage…" : "Remove…"}
              </button>
            </Menu>
          </li>
        ))}
      </ul>
      <Form
        className={`${cardClass} grid items-end gap-x-4 gap-y-5 md:grid-cols-[1fr_auto_auto]`}
        onSubmit={sendInvite}
      >
        <Field label="Invite someone by email">
          <input name="email" type="email" required placeholder="name@example.com" className={inputClass} />
        </Field>
        <RoleSelect
          className="bg-white"
          aria-label="What they can do"
          value={newRole}
          onChange={({ target }) => setNewRole(target.value as Role)}
        />
        <p className="text-soft md:order-last md:col-span-3">{ROLES[newRole].can}</p>
        <Button variant="action" type="submit" disabled={busy}>
          {busy ? "Working…" : "Send invite"}
        </Button>
      </Form>
      <ErrorText>{error}</ErrorText>
    </section>
  );
}
