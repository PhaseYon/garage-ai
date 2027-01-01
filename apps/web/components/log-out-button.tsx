"use client";

import { useClerk } from "@clerk/nextjs";
import { LOCAL } from "@/lib/auth";
import { startOver } from "@/lib/garage";
import { attempt } from "@/lib/toasts";
import { Button } from "./ui";

function ClerkLogOut() {
  const { signOut } = useClerk();
  const logOut = async () => {
    await signOut({ redirectUrl: "/" });
    startOver("/");
  };
  return <Button onClick={() => void attempt(logOut)}>Log out</Button>;
}

export const LogOutButton = LOCAL ? () => null : ClerkLogOut;
