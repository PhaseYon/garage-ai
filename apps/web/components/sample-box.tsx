import type { ReactNode } from "react";

const BARS = [3, 1, 2, 1, 3, 2, 1, 1, 3, 1, 2, 3, 1, 1, 2, 1, 3, 1, 2, 2, 1, 3];

export function Barcode({ className }: { className: string }) {
  return (
    <span aria-hidden="true" className={`flex justify-between ${className}`}>
      {BARS.map((width, index) => (
        <span key={index} className="bg-ink" style={{ flexGrow: width, marginRight: "3%" }} />
      ))}
    </span>
  );
}

export function SampleBox({ className }: { className: string }) {
  return (
    <svg viewBox="0 0 320 280" aria-hidden="true" className={className}>
      <ellipse cx="164" cy="252" rx="140" ry="16" fill="#16161a" opacity="0.14" />
      <path d="M28 92h204v158H28z" fill="#c9a06c" />
      <path d="M232 92l60-44v148l-60 54z" fill="#a98250" />
      <path d="M28 92l60-44h204l-60 44z" fill="#dfbd8f" />
      <path d="M112 92l60-44h26l-60 44v30h-26z" fill="#e9dcc0" />
      <path d="M44 142h108v88H44z" fill="#fff" />
      <path d="M54 152h22v8H54zM54 168h66v8H54z" fill="#16161a" />
      <path d="M54 183h80v4H54z" fill="#8a8a93" />
      <path
        d="M54 198h4v22h-4zM61 198h2v22h-2zM66 198h6v22h-6zM75 198h2v22h-2zM80 198h3v22h-3zM87 198h6v22h-6zM96 198h2v22h-2zM101 198h4v22h-4zM109 198h2v22h-2zM114 198h6v22h-6zM123 198h3v22h-3zM130 198h2v22h-2zM135 198h6v22h-6z"
        fill="#16161a"
      />
    </svg>
  );
}

export function Phone({ children }: { children: ReactNode }) {
  return (
    <div className="h-124 w-68 max-w-full rounded-[2.75rem] bg-ink p-2 shadow-[0_1.5rem_4rem_#00000040] lg:h-136">
      <div className="relative h-full overflow-hidden rounded-[2.25rem] bg-white text-[0.9375rem]/5 text-ink">
        {children}
      </div>
    </div>
  );
}
