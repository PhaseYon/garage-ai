"use client";

import { useState } from "react";
import { Button } from "./ui";

export function SignUpButton() {
  const [pressed, setPressed] = useState(false);
  return (
    <Button aria-live="polite" onClick={() => setPressed(true)}>
      {pressed ? "Not taking sign-ups right now" : "Sign up"}
    </Button>
  );
}
