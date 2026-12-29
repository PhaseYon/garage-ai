"use client";

import { RedirectToSignIn, useAuth } from "@clerk/nextjs";
import type { ReactNode } from "react";

export function LoginGate({ children }: { children: ReactNode }) {
  const { isLoaded, isSignedIn } = useAuth();
  if (!isLoaded) return null;
  return isSignedIn ? children : <RedirectToSignIn />;
}
