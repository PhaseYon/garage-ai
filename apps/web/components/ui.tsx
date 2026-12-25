import type { ComponentProps, ReactNode } from "react";

const BUTTON =
  "inline-flex min-h-11 cursor-pointer items-center justify-center rounded-lg border px-4 py-2 text-center font-medium disabled:cursor-default disabled:opacity-50 aria-pressed:border-accent aria-pressed:bg-accent aria-pressed:text-on-accent";

const VARIANTS = {
  primary: "border-accent bg-accent text-on-accent",
  secondary: "border-line bg-card",
  danger: "border-line bg-card text-danger",
};

export const buttonClass = (variant: keyof typeof VARIANTS = "secondary") =>
  `${BUTTON} ${VARIANTS[variant]}`;

export const inputClass =
  "min-h-11 w-full rounded-lg border border-line bg-card px-3 py-2 text-base font-normal disabled:opacity-60";

export const linkClass = "text-accent underline underline-offset-2";

export function Button({
  variant,
  className = "",
  ...props
}: ComponentProps<"button"> & { variant?: keyof typeof VARIANTS }) {
  return <button type="button" className={`${buttonClass(variant)} ${className}`} {...props} />;
}

export function Card({ title, children }: { title?: string; children: ReactNode }) {
  return (
    <section className="grid grid-cols-1 gap-4 rounded-xl border border-line bg-card p-4">
      {title && <h2 className="text-lg font-semibold">{title}</h2>}
      {children}
    </section>
  );
}

export function Field({
  label,
  hint,
  children,
}: {
  label: string;
  hint?: ReactNode;
  children: ReactNode;
}) {
  return (
    <label className="grid content-start gap-1 font-medium">
      {label}
      {children}
      {hint && <span className="text-sm font-normal text-muted">{hint}</span>}
    </label>
  );
}

export function ErrorText({ children }: { children?: ReactNode }) {
  return children ? (
    <p role="alert" className="break-words text-danger">
      {children}
    </p>
  ) : null;
}

export function StatusText({ children }: { children?: ReactNode }) {
  return (
    <p role="status" className="text-muted empty:hidden">
      {children}
    </p>
  );
}

export function OutsideLink({ href, children }: { href: string; children: ReactNode }) {
  return (
    <a href={href} target="_blank" rel="noopener noreferrer" className={linkClass}>
      {children}
    </a>
  );
}

export function PhotoButton({
  label,
  onPick,
  useCamera = false,
  variant,
  disabled,
}: {
  label: string;
  onPick: (photo: File) => void;
  useCamera?: boolean;
  variant?: keyof typeof VARIANTS;
  disabled?: boolean;
}) {
  return (
    <label className={`${buttonClass(variant)} ${disabled ? "pointer-events-none opacity-50" : ""}`}>
      {label}
      <input
        type="file"
        accept="image/*"
        capture={useCamera ? "environment" : undefined}
        disabled={disabled}
        className="sr-only"
        onChange={({ target }) => {
          const photo = target.files?.[0];
          target.value = "";
          if (photo) onPick(photo);
        }}
      />
    </label>
  );
}
