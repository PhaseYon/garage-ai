"use client";

import { RedirectToSignIn, useAuth } from "@clerk/nextjs";
import type { ReactNode } from "react";
import { LOCAL } from "@/lib/auth";
import { reload } from "@/lib/cache";
import { useAction } from "@/lib/hooks";
import { ME, useMe } from "@/lib/me";
import { LogOutButton } from "./log-out-button";
import { Nav } from "./nav";
import { Button, LoadingRows, Message } from "./ui";
import { UnsentBoxes } from "./unsent-boxes";

const Waiting = () => (
  <div className="px-5 pt-20 md:px-0">
    <LoadingRows />
  </div>
);

function Inside({ children }: { children: ReactNode }) {
  const { me, error, canEdit } = useMe();
  const { busy, run } = useAction();

  if (!me) {
    return error ? (
      <Message title="Can’t open your garage">
        <p className="text-soft">{error}</p>
        <div className="flex flex-wrap justify-center gap-3">
          <Button variant="action" disabled={busy} onClick={() => run(() => reload(ME))}>
            {busy ? "Trying…" : "Try again"}
          </Button>
          <LogOutButton />
        </div>
      </Message>
    ) : (
      <>
        <Nav />
        <Waiting />
      </>
    );
  }
  return (
    <>
      <Nav />
      {!canEdit && (
        <p className="px-5 pt-3 text-soft md:px-0">You can look at everything, but not change it.</p>
      )}
      <UnsentBoxes />
      <main className="flex flex-1 flex-col *:flex-1">{children}</main>
    </>
  );
}

function LoggedIn({ children }: { children: ReactNode }) {
  const { isLoaded, isSignedIn } = useAuth();
  if (!isLoaded) return <Waiting />;
  return isSignedIn ? <Inside>{children}</Inside> : <RedirectToSignIn />;
}

export const Access = LOCAL ? Inside : LoggedIn;
