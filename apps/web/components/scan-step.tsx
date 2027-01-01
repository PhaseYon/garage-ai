import type { ReactNode } from "react";

export function ScanStep({
  view,
  title,
  hint,
  children,
}: {
  view: ReactNode;
  title: string;
  hint?: string;
  children: ReactNode;
}) {
  return (
    <div className="flex flex-1 flex-col md:flex-none">
      <div className="relative mx-5 grid min-h-32 flex-1 place-items-center overflow-hidden rounded-3xl bg-fill md:mx-0 md:h-80 md:flex-none">
        {view}
      </div>
      <div role="status" className="min-h-28 px-5 pt-4 text-center md:min-h-0 md:pt-6">
        <h1>{title}</h1>
        <p className="text-balance text-soft wrap-anywhere">{hint}</p>
      </div>
      <div className="grid justify-items-center gap-1 px-5 pt-1 pb-3 text-center md:gap-3 md:pt-5">
        {children}
      </div>
    </div>
  );
}
