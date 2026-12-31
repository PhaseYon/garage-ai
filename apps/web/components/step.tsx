import type { ReactNode } from "react";

type StepProps = { title: string } & Partial<
  Record<"hint" | "view" | "under" | "action" | "children", ReactNode>
>;

export function Step({ title, hint, view, under, action, children }: StepProps) {
  return (
    <div className="flex flex-1 flex-col max-md:pt-4 md:col-span-2 md:mx-auto md:grid md:w-full md:max-w-xl md:gap-6">
      <div className="relative mx-8 grid min-h-24 flex-1 place-items-center overflow-hidden rounded-lg bg-fill md:order-1 md:mx-0 md:h-72">
        {view}
      </div>
      <div role="status" className="min-h-24 px-8 pt-4 text-center md:min-h-0 md:p-0 md:text-left">
        <h1>{title}</h1>
        <p className="text-soft wrap-anywhere">{hint}</p>
      </div>
      <div className="sticky bottom-[calc(4rem+env(safe-area-inset-bottom))] grid justify-items-center gap-2 bg-white px-8 py-2 text-center md:static md:order-2 md:flex md:gap-6 md:p-0">
        {action}
        {under}
      </div>
      {children && <div className="hidden md:order-3 md:block">{children}</div>}
    </div>
  );
}
