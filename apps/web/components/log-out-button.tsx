"use client";

import { useClerk } from "@clerk/nextjs";
import { LOCAL } from "@/lib/auth";
import { Button } from "./ui";

function ClerkLogOut() {
  const { signOut } = useClerk();
  return <Button onClick={() => signOut({ redirectUrl: "/" })}>Log out</Button>;
}

export const LogOutButton = LOCAL ? () => null : ClerkLogOut;
