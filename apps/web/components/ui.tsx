import type { ComponentProps, ReactNode, Ref } from "react";

const DOT =
  "grid size-32 shrink-0 cursor-pointer place-items-center whitespace-pre-line rounded-full px-2 text-center text-2xl/7 short:size-24 short:text-xl/6 md:size-auto md:min-h-12 md:px-6 md:text-base md:whitespace-normal disabled:cursor-default disabled:bg-fill disabled:text-soft has-disabled:bg-fill has-disabled:text-soft";

const VARIANTS = {
  dot: `${DOT} bg-accent font-medium text-white`,
  main: "min-h-14 w-full cursor-pointer rounded-full bg-accent px-6 text-xl font-medium text-white disabled:cursor-default disabled:bg-fill disabled:text-soft",
  pill: "inline-flex min-h-12 w-fit cursor-pointer items-center justify-center rounded-full bg-fill px-6 disabled:cursor-default disabled:text-soft has-disabled:text-soft",
  action:
    "inline-flex min-h-12 w-fit cursor-pointer items-center justify-center rounded-full bg-accent px-6 font-medium text-white disabled:cursor-default disabled:bg-fill disabled:text-soft",
  plain: "inline-grid min-h-12 min-w-12 cursor-pointer place-items-center text-soft disabled:cursor-default",
};

type Variant = keyof typeof VARIANTS;

export const inputClass =
  "min-h-12 w-full rounded-none border-b border-line bg-transparent py-2 text-ink placeholder:text-soft outline-none! focus:border-ink focus:shadow-[0_2px_0_var(--color-ink)] disabled:text-soft disabled:opacity-100";

export const DETAIL_LIMIT = 65;

export const checkboxClass = "size-6 shrink-0 accent-ink";

export const linkClass = "-my-3 inline-block py-3 underline underline-offset-4";

export function Button({
  variant = "pill",
  className = "",
  ...props
}: ComponentProps<"button"> & { variant?: Variant }) {
  return <button type="button" className={`${VARIANTS[variant]} ${className}`} {...props} />;
}

export function Form({
  onSubmit,
  ...props
}: Omit<ComponentProps<"form">, "onSubmit"> & { onSubmit: (form: HTMLFormElement) => unknown }) {
  return (
    <form
      onSubmit={(event) => {
        event.preventDefault();
        void onSubmit(event.currentTarget);
      }}
      {...props}
    />
  );
}

export function PhotoButton({
  ref,
  label,
  onPick,
  useCamera = false,
  variant = "pill",
  disabled,
}: {
  ref?: Ref<HTMLInputElement>;
  label: string;
  onPick: (photo: File) => void;
  useCamera?: boolean;
  variant?: Variant;
  disabled?: boolean;
}) {
  return (
    <label className={VARIANTS[variant]}>
      {label}
      <input
        ref={ref}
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

export function Content({ className = "", children }: { className?: string; children: ReactNode }) {
  return (
    <div className={`grid flex-1 grid-cols-1 content-start gap-8 px-8 pb-8 md:p-0 ${className}`}>
      {children}
    </div>
  );
}

export function Dock({
  note,
  under,
  children,
}: Partial<Record<"note" | "under" | "children", ReactNode>>) {
  return (
    <div className="sticky bottom-[calc(4rem+env(safe-area-inset-bottom))] grid justify-items-center gap-2 bg-white px-8 py-2 text-center md:top-12 md:bottom-auto md:p-0">
      <div className="empty:hidden md:order-last">{note}</div>
      <div className="flex w-full justify-center empty:hidden md:justify-start">{children}</div>
      <div className="flex w-full *:flex-1 empty:hidden md:flex-col">{under}</div>
    </div>
  );
}

export function BigNumber({ children }: { children: string }) {
  const widest = `${(100 / (children.length * 0.6)).toFixed(1)}cqi`;
  return (
    <div className="@container">
      <p
        className="-ml-1.5 whitespace-nowrap text-[min(var(--widest),5.5rem)] leading-24 font-light tracking-[-0.045em] tabular-nums md:-ml-2.5 md:text-[min(var(--widest),9rem)] md:leading-36"
        style={{ "--widest": widest } as React.CSSProperties}
      >
        {children}
      </p>
    </div>
  );
}

export function Message({ title, children }: { title: string; children: ReactNode }) {
  return (
    <div className="m-auto px-8 text-center md:m-0 md:p-0 md:text-left">
      <h2 className="text-2xl font-light">{title}</h2>
      <p className="text-soft">{children}</p>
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
    <label className="grid content-start text-soft">
      {label}
      {children}
      {hint && <span className="pt-2">{hint}</span>}
    </label>
  );
}

export function ErrorText({ children }: { children?: ReactNode }) {
  return children ? (
    <p role="alert" className="font-medium wrap-anywhere">
      {children}
    </p>
  ) : null;
}

export function StatusText({ children }: { children?: ReactNode }) {
  return (
    <p role="status" className="text-soft wrap-anywhere empty:hidden">
      {children}
    </p>
  );
}

export function Loading({ error, done = false }: { error?: string; done?: boolean }) {
  return error ? <ErrorText>{error}</ErrorText> : <StatusText>{!done && "Loading…"}</StatusText>;
}

export function OutsideLink({ href, children }: { href: string; children: ReactNode }) {
  return (
    <a href={href} target="_blank" rel="noopener noreferrer" className={linkClass}>
      {children}
    </a>
  );
}
