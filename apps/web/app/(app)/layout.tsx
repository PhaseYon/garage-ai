import type { ReactNode } from "react";
import { Access } from "@/components/access";
import { QuestionDialog } from "@/components/question-dialog";
import { Toasts } from "@/components/toasts";

export default function AppLayout({ children }: { children: ReactNode }) {
  return (
    <div className="mx-auto flex min-h-dvh max-w-6xl flex-col pb-[calc(4rem+env(safe-area-inset-bottom))] md:px-12 md:pb-0">
      <Access>{children}</Access>
      <Toasts />
      <QuestionDialog />
    </div>
  );
}
