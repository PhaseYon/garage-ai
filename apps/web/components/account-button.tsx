"use client";

import { useClerk } from "@clerk/nextjs";
import { Button } from "./ui";

export function AccountButton() {
  const { signOut } = useClerk();
  return <Button onClick={() => signOut({ redirectUrl: "/" })}>Log out</Button>;
}
