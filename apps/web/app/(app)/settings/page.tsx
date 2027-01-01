"use client";

import { Garages } from "@/components/garages";
import { LogOutButton } from "@/components/log-out-button";
import { People } from "@/components/people";
import { Page, SaveField } from "@/components/ui";
import { reload } from "@/lib/cache";
import { saveGarage, useMe } from "@/lib/me";
import { ITEMS } from "@/lib/moves";

export default function SettingsPage() {
  const { me, garage, isOwner } = useMe();
  if (!me || !garage) return null;
  const { name, ships_from, discount_percent, monthly_goal } = garage;
  return (
    <Page title="Settings">
      <section className="grid max-w-2xl gap-5">
        <h2>This garage</h2>
        {!isOwner && <p className="text-soft">Only an owner can change these.</p>}
        <fieldset disabled={!isOwner} className="grid gap-x-10 gap-y-7 md:grid-cols-2">
          <SaveField
            label="Name"
            maxLength={60}
            value={name}
            onSave={(name) => saveGarage({ name: name ?? "" })}
          />
          <SaveField
            label="Ships from"
            maxLength={100}
            placeholder="Springfield, IL"
            hint="Your town and state. eBay shows it to buyers."
            value={ships_from}
            onSave={(town) => saveGarage({ ships_from: town ?? "" })}
          />
          <SaveField
            label="Discount (%)"
            inputMode="numeric"
            hint="How far under the market price to list. You can change it for one box."
            value={String(discount_percent)}
            onSave={async (percent) => {
              await saveGarage({ discount_percent: Number(percent ?? 0) });
              await reload(ITEMS);
            }}
          />
          <div id="goal" className="scroll-mt-4">
            <SaveField
              label="Monthly goal"
              inputMode="decimal"
              prefix="$"
              placeholder="No goal"
              hint="What you’d like to make each month. Home shows how close you are."
              value={monthly_goal ? String(Number(monthly_goal)) : ""}
              onSave={(goal) => saveGarage({ monthly_goal: goal })}
            />
          </div>
        </fieldset>
      </section>
      {isOwner && me.has_logins && <People />}
      <Garages />
      {me.has_logins && (
        <section className="grid justify-items-start gap-4">
          <h2>Your account</h2>
          <p className="wrap-anywhere text-soft">Logged in as {me.email}</p>
          <LogOutButton />
        </section>
      )}
    </Page>
  );
}
