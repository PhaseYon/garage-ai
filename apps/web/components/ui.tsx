import type { ComponentProps, ReactNode } from "react";
import { Icon } from "./icon";

const BUTTON =
  "inline-flex min-h-12 cursor-pointer items-center justify-center gap-2 rounded-xl px-4 py-2 text-center font-semibold disabled:cursor-default disabled:opacity-50 aria-pressed:bg-accent aria-pressed:text-on-accent";

const VARIANTS = {
  primary: "bg-accent text-on-accent",
  secondary: "bg-soft",
  danger: "bg-danger/10 text-danger",
};

export const buttonClass = (variant: keyof typeof VARIANTS = "secondary") =>
  `${BUTTON} ${VARIANTS[variant]}`;

export const inputClass =
  "min-h-12 w-full rounded-xl border border-line bg-page px-3 py-2 text-base font-normal disabled:opacity-60";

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
    <section className="grid grid-cols-1 gap-4 rounded-2xl border border-line bg-card p-4 sm:p-5">
      {title && <h2 className="text-lg font-semibold">{title}</h2>}
      {children}
    </section>
  );
}

const TONES = {
  todo: "bg-warn/12 text-warn",
  good: "bg-good/12 text-good",
  bad: "bg-danger/12 text-danger",
  quiet: "bg-soft text-muted",
};

export type Tone = keyof typeof TONES;

export function Badge({ tone, children }: { tone: Tone; children: ReactNode }) {
  return (
    <span className={`w-fit rounded-full px-2.5 py-0.5 text-xs font-semibold ${TONES[tone]}`}>
      {children}
    </span>
  );
}

export function ActionBar({ children }: { children: ReactNode }) {
  return (
    <div className="sticky bottom-[calc(4rem+env(safe-area-inset-bottom))] -mx-4 grid gap-2 border-t border-line bg-card p-4 sm:bottom-0 sm:mx-0 sm:rounded-2xl sm:border">
      {children}
    </div>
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
  className = "",
  variant,
  disabled,
}: {
  label: string;
  onPick: (photo: File) => void;
  useCamera?: boolean;
  className?: string;
  variant?: keyof typeof VARIANTS;
  disabled?: boolean;
}) {
  return (
    <label
      className={`${buttonClass(variant)} ${disabled ? "pointer-events-none opacity-50" : ""} ${className}`}
    >
      {useCamera && <Icon name="camera" />}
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
