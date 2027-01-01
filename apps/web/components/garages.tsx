"use client";

import { api } from "@/lib/api";
import { reload } from "@/lib/cache";
import { openGarage } from "@/lib/garage";
import { useAction } from "@/lib/hooks";
import { ME, useMe } from "@/lib/me";
import { toast } from "@/lib/toasts";
import type { Invited } from "@/lib/types";
import { showInvite } from "./people";
import { Button, closePopup, ErrorText, Field, Form, inputClass, Popup } from "./ui";

function NewGarage({ hasLogins }: { hasLogins: boolean }) {
  const { busy, error, run } = useAction();

  const start = (form: HTMLFormElement) =>
    run(async () => {
      const values = new FormData(form);
      const name = String(values.get("name")).trim();
      const email = String(values.get("email") ?? "").trim();
      const invited = await api<Invited>("/garages", "POST", { name, email: email || null });
      await reload(ME);
      if (email) showInvite(email, invited);
      else toast({ text: `${name} is ready. Open it from the list` });
      closePopup(form);
    });

  return (
    <Popup
      title="A new garage"
      trigger="Start another garage"
      variant="pill"
      panelClass="from-left md:w-96"
      startsTyping
    >
      <Form className="grid gap-5 px-4 pb-3 md:px-3" onSubmit={start}>
        <p>It starts empty. Nobody in your other garages can see it.</p>
        <Field label="Name">
          <input name="name" required maxLength={60} className={inputClass} />
        </Field>
        {hasLogins && (
          <Field
            label="Who is it for?"
            hint="Leave this empty if it’s yours. Otherwise they own it, and you can’t see inside."
          >
            <input name="email" type="email" placeholder="name@example.com" className={inputClass} />
          </Field>
        )}
        <ErrorText>{error}</ErrorText>
        <Button variant="action" type="submit" disabled={busy}>
          {busy ? "Starting…" : "Start it"}
        </Button>
      </Form>
    </Popup>
  );
}

export function Garages() {
  const { me, garage: current } = useMe();
  if (!me || (me.garages.length < 2 && !me.starts_garages)) return null;
  return (
    <section className="grid max-w-2xl justify-items-start gap-4">
      <h2>Your garages</h2>
      <ul className="w-full">
        {me.garages.map(({ role, garage: { id, name } }) => (
          <li key={id} className="flex min-h-16 items-center gap-4 border-b border-fill">
            <span className="min-w-0 flex-1">
              <span className="block truncate">{name}</span>
              <span className="text-soft">
                {role === "admin" ? "You own it" : "You were invited"}
              </span>
            </span>
            {id === current?.id ? (
              <span className="px-5 text-soft">Open now</span>
            ) : (
              <Button onClick={() => openGarage(id)}>Open</Button>
            )}
          </li>
        ))}
      </ul>
      {me.starts_garages && <NewGarage hasLogins={me.has_logins} />}
    </section>
  );
}
