"use client";

import Link from "next/link";
import {
  type ComponentProps,
  type ReactNode,
  type Ref,
  useEffect,
  useEffectEvent,
  useId,
  useRef,
  useState,
} from "react";
import { useAction } from "@/lib/hooks";
import { attempt } from "@/lib/toasts";
import { Icon, type IconName } from "./icon";

const PILL =
  "inline-flex min-h-12 w-fit shrink-0 cursor-pointer items-center justify-center gap-2 rounded-full px-5 whitespace-nowrap transition-colors disabled:cursor-default has-disabled:cursor-default";

const VARIANTS = {
  shutter:
    "relative size-20 shrink-0 cursor-pointer overflow-hidden rounded-full border-4 border-accent text-[0] before:absolute before:inset-1 before:rounded-full before:bg-accent before:transition-transform active:before:scale-90 disabled:border-line/40 disabled:before:bg-fill",
  step: `${PILL} my-2 min-h-16 w-full max-w-72 bg-accent text-xl font-medium text-white short:min-h-12 md:my-0 md:min-h-12 md:w-fit md:text-base disabled:bg-fill disabled:text-soft`,
  action: `${PILL} bg-accent font-medium text-white hover:bg-accent/90 disabled:bg-line/25 disabled:text-soft has-disabled:bg-line/25 has-disabled:text-soft`,
  pill: `${PILL} bg-fill hover:bg-line/25 disabled:text-soft has-disabled:text-soft`,
  card: `${PILL} bg-white hover:bg-white/60 disabled:text-soft`,
  plain: `${PILL} px-2! text-soft hover:text-ink`,
  icon: "inline-grid size-12 shrink-0 cursor-pointer place-items-center rounded-full hover:bg-fill disabled:cursor-default disabled:text-line disabled:hover:bg-transparent",
  tile: "grid aspect-square w-40 shrink-0 cursor-pointer place-items-center rounded-2xl border border-dashed border-line text-soft hover:border-ink hover:text-ink md:w-full",
};

export type Variant = keyof typeof VARIANTS;

export const buttonClass = (variant: Variant = "pill") => VARIANTS[variant];

export const inputClass =
  "min-h-12 w-full rounded-none border-b border-line bg-transparent py-2 text-ink placeholder:text-soft outline-none! focus:border-ink focus:shadow-[0_2px_0_var(--color-ink)] disabled:text-soft disabled:opacity-100";

export const DETAIL_LIMIT = 65;

export function PillSelect({ className = "bg-fill", ...props }: ComponentProps<"select">) {
  return (
    <span className={`relative flex min-h-12 shrink-0 items-center rounded-full ${className}`}>
      <select
        className="min-h-12 w-full cursor-pointer appearance-none rounded-full bg-transparent pr-10 pl-4 text-ellipsis disabled:cursor-default disabled:text-soft disabled:opacity-100"
        {...props}
      />
      <Icon name="down" className="pointer-events-none absolute right-4 size-4" />
    </span>
  );
}

export const checkboxClass = "size-6 shrink-0 cursor-pointer accent-accent";

export const linkClass = "-my-3 inline-block py-3 underline underline-offset-4";

export const cardClass = "rounded-3xl bg-fill p-5 md:p-6";

export const tabClass =
  "min-h-12 shrink-0 cursor-pointer rounded-full px-3.5 text-soft hover:text-ink aria-[current]:bg-tint aria-[current]:font-medium aria-[current]:text-accent";

export function Button({
  variant,
  className = "",
  ...props
}: ComponentProps<"button"> & { variant?: Variant }) {
  return <button type="button" className={`${buttonClass(variant)} ${className}`} {...props} />;
}

export function ButtonLink({
  variant,
  className = "",
  ...props
}: ComponentProps<typeof Link> & { variant?: Variant }) {
  return <Link className={`${buttonClass(variant)} ${className}`} {...props} />;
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
  variant,
  className = "",
  disabled,
}: {
  ref?: Ref<HTMLInputElement>;
  label: string;
  onPick: (photo: File) => void;
  useCamera?: boolean;
  variant?: Variant;
  className?: string;
  disabled?: boolean;
}) {
  return (
    <label className={`${buttonClass(variant)} ${className}`}>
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

export function Page({
  title,
  className = "",
  children,
}: {
  title: string;
  className?: string;
  children: ReactNode;
}) {
  return (
    <div className="px-5 pb-10 md:px-0 md:pt-4 md:pb-20">
      <h1 className="flex min-h-16 items-center md:min-h-20 md:text-3xl">{title}</h1>
      <div className={`grid grid-cols-1 content-start gap-10 ${className}`}>{children}</div>
    </div>
  );
}

const whenStill = (element: Element) =>
  Promise.allSettled(element.getAnimations().map(({ finished }) => finished));

export function Popup({
  label,
  title,
  trigger,
  variant = "icon",
  className = "",
  panelClass = "md:w-96",
  closesOnPress = false,
  startsTyping = false,
  children,
}: {
  label?: string;
  title?: string;
  trigger: ReactNode;
  variant?: Variant;
  className?: string;
  panelClass?: string;
  closesOnPress?: boolean;
  startsTyping?: boolean;
  children: ReactNode;
}) {
  const id = useId();
  const anchor = `--popup-${id.replaceAll(/\W/g, "")}`;
  const [isOpen, setIsOpen] = useState(false);
  return (
    <>
      <Button
        variant={variant}
        aria-label={label}
        popoverTarget={id}
        className={className}
        style={{ anchorName: anchor }}
      >
        {trigger}
      </Button>
      <div
        id={id}
        popover="auto"
        aria-label={title ?? label}
        className={`sheet ${panelClass}`}
        style={{ positionAnchor: anchor }}
        onBeforeToggle={({ newState }) => newState === "open" && setIsOpen(true)}
        onToggle={async ({ newState, currentTarget: panel }) => {
          if (startsTyping && newState === "open") panel.querySelector("input")?.focus();
          if (newState === "open") return;
          await whenStill(panel);
          setIsOpen(panel.matches(":popover-open"));
        }}
        onClick={closesOnPress ? (event) => event.currentTarget.hidePopover() : undefined}
      >
        {isOpen && title && (
          <p className={`px-4 py-2 text-soft md:px-3 ${closesOnPress ? "md:hidden" : ""}`}>{title}</p>
        )}
        {isOpen && children}
      </div>
    </>
  );
}

export const closePopup = (inside: Element) =>
  inside.closest<HTMLElement>("[popover]")?.hidePopover();

export function Menu({
  icon = "more",
  ...props
}: Omit<ComponentProps<typeof Popup>, "trigger" | "closesOnPress"> & { icon?: IconName }) {
  return <Popup trigger={<Icon name={icon} />} panelClass="md:w-64" closesOnPress {...props} />;
}

export const menuItemClass =
  "flex min-h-12 w-full cursor-pointer items-center gap-3 rounded-xl px-4 text-left text-ink hover:bg-fill aria-[current]:font-semibold aria-[current]:text-accent md:min-h-11 md:px-3";

export function BigNumber({ children }: { children: string }) {
  const widest = `${(100 / (children.length * 0.6)).toFixed(1)}cqi`;
  return (
    <div className="@container">
      <p
        className="-ml-1 whitespace-nowrap text-[min(var(--widest),4.5rem)] leading-20 font-light tracking-[-0.045em] md:-ml-1.5 md:text-[min(var(--widest),6rem)] md:leading-28"
        style={{ "--widest": widest } as React.CSSProperties}
      >
        {children}
      </p>
    </div>
  );
}

export function Message({ title, children }: { title: string; children: ReactNode }) {
  return (
    <div className="m-auto grid max-w-md justify-items-center gap-4 px-8 py-16 text-center">
      <h2 className="text-2xl">{title}</h2>
      {children}
    </div>
  );
}

export function Field({
  label,
  labelClass,
  note,
  hint,
  children,
}: {
  label: string;
  labelClass?: string;
  note?: string;
  hint?: ReactNode;
  children: ReactNode;
}) {
  return (
    <label className="grid w-full content-start text-soft">
      <span className={labelClass}>
        {label}
        {note && <span className="pl-2 text-ink">{note}</span>}
      </span>
      {children}
      {hint && <span className="pt-2">{hint}</span>}
    </label>
  );
}

export function SaveField({
  label,
  labelClass,
  hint,
  value,
  prefix,
  onSave,
  className = "",
  ...props
}: Omit<ComponentProps<"input">, "value"> & {
  label: string;
  labelClass?: string;
  hint?: ReactNode;
  value: string;
  onSave: (value: string | null) => Promise<unknown>;
}) {
  const [draft, setDraft] = useState<string>();
  const [wasSaved, setWasSaved] = useState(false);
  const { busy, error, run } = useAction();
  const sending = useRef<Promise<unknown>>(undefined);
  const next = draft?.trim() ?? value;

  const send = () =>
    (sending.current ??= onSave(next || null).finally(() => {
      sending.current = undefined;
    }));
  const save = () => {
    if (next === value) return setDraft(undefined);
    void run(async () => {
      await send();
      setDraft(undefined);
      setWasSaved(true);
    });
  };

  const leave = useEffectEvent(() => {
    if (next !== value) void attempt(send);
  });
  useEffect(() => () => leave(), []);

  return (
    <Field
      label={label}
      labelClass={labelClass}
      note={busy ? "Saving…" : wasSaved && draft === undefined ? "Saved" : undefined}
      hint={error ? <ErrorText>{error}</ErrorText> : hint}
    >
      <span className="relative block">
        {prefix && (
          <span aria-hidden="true" className="absolute left-0 flex h-12 items-center">
            {prefix}
          </span>
        )}
        <input
          className={`${inputClass} ${prefix ? "pl-4 tabular-nums" : ""} ${className}`}
          value={draft ?? value}
          readOnly={busy}
          onChange={(event) => setDraft(event.target.value)}
          onBlur={save}
          onKeyDown={(event) => {
            if (event.key === "Enter") event.currentTarget.blur();
            if (event.key === "Escape") setDraft(undefined);
          }}
          {...props}
        />
      </span>
    </Field>
  );
}

export function ErrorText({ children }: { children?: ReactNode }) {
  return children ? (
    <span role="alert" className="block font-medium text-ink wrap-anywhere">
      {children}
    </span>
  ) : null;
}

export const BottomBar = ({
  error,
  className = "md:static md:p-0",
  children,
}: {
  error?: string;
  className?: string;
  children: ReactNode;
}) => (
  <div
    className={`bottom-bar fixed inset-x-0 bottom-[calc(4rem+env(safe-area-inset-bottom))] z-10 grid gap-2 bg-white px-5 py-3 not-has-[a,button,label]:hidden ${className}`}
  >
    <ErrorText>{error}</ErrorText>
    <div className="flex gap-3 *:flex-1 md:*:flex-none">{children}</div>
  </div>
);

export function StatusText({ children }: { children?: ReactNode }) {
  return (
    <p role="status" className="text-soft wrap-anywhere empty:hidden">
      {children}
    </p>
  );
}

export function Skeleton({ className = "" }: { className?: string }) {
  return <div aria-hidden="true" className={`animate-pulse rounded-2xl bg-fill ${className}`} />;
}

export function LoadingRows({ error }: { error?: string }) {
  if (error) return <ErrorText>{error}</ErrorText>;
  return (
    <div role="status" aria-label="Loading" className="grid gap-4">
      {["w-2/3", "w-full", "w-4/5"].map((width) => (
        <Skeleton key={width} className={`h-16 ${width}`} />
      ))}
    </div>
  );
}

export function OutsideLink({
  href,
  className = linkClass,
  children,
}: {
  href: string;
  className?: string;
  children: ReactNode;
}) {
  return (
    <a href={href} target="_blank" rel="noopener noreferrer" className={className}>
      {children}
    </a>
  );
}
