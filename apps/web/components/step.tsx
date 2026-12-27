import type { ReactNode } from "react";
import { Dock } from "./ui";

interface StepProps {
  title: string;
  hint?: ReactNode;
  above?: ReactNode;
  view?: ReactNode;
  under?: ReactNode;
  action?: ReactNode;
  children?: ReactNode;
}

export function Step({ title, hint, above, view, under, action, children }: StepProps) {
  return (
    <>
      <div className="flex flex-1 flex-col max-md:pt-4">
        {above}
        {view && (
          <div className="relative mx-8 grid min-h-24 flex-1 place-items-center overflow-hidden rounded-lg bg-fill md:mx-0 md:h-96 md:flex-none">
            {view}
          </div>
        )}
        <div role="status" className="min-h-24 px-8 pt-4 text-center md:px-0 md:text-left md:first:pt-0">
          <h1>{title}</h1>
          <p className="text-soft wrap-anywhere">{hint}</p>
        </div>
        {children}
      </div>
      <Dock under={under}>{action}</Dock>
    </>
  );
}
