import type { ReactNode } from "react";
import { FailedBoxes } from "@/components/failed-boxes";
import { LoginGate } from "@/components/login-gate";
import { Heading, Nav } from "@/components/nav";
import { ReadOnlyNote } from "@/components/read-only-note";
import { LOCAL } from "@/lib/auth";

export default function AppLayout({ children }: { children: ReactNode }) {
  const app = (
    <div className="relative mx-auto flex min-h-dvh max-w-6xl flex-col pb-[calc(4rem+env(safe-area-inset-bottom))] md:px-12 md:pb-0">
      <Nav />
      <Heading />
      <ReadOnlyNote />
      <FailedBoxes />
      <main className="flex flex-1 flex-col md:grid md:grid-cols-[minmax(0,1fr)_12rem] md:items-start md:gap-x-16 md:py-12">
        {children}
      </main>
    </div>
  );
  return LOCAL ? app : <LoginGate>{app}</LoginGate>;
}
