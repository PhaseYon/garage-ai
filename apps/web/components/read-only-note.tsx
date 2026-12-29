"use client";

import { useApi } from "@/lib/hooks";
import type { Member } from "@/lib/types";

export function ReadOnlyNote() {
  const { data } = useApi<Member>("/me");
  if (data?.role !== "viewer") return null;
  return <p className="px-8 pb-4 text-soft md:px-0">You can look at everything, but not change it.</p>;
}
