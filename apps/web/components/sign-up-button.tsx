"use client";

import { useState } from "react";
import { Button, type Variant } from "./ui";

export function SignUpButton({ variant }: { variant?: Variant }) {
  const [pressed, setPressed] = useState(false);
  return (
    <Button variant={variant} aria-live="polite" onClick={() => setPressed(true)}>
      {pressed ? "Not taking sign-ups right now" : "Sign up"}
    </Button>
  );
}
