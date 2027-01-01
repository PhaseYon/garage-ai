const PATHS = {
  gear: "M12 8.8a3.2 3.2 0 1 0 0 6.4 3.2 3.2 0 0 0 0-6.4M10.3 3h3.4l.5 2.6 1.9 1.1 2.5-.9 1.7 2.9-2 1.8v2.2l2 1.8-1.7 2.9-2.5-.9-1.9 1.1-.5 2.6h-3.4l-.5-2.6-1.9-1.1-2.5.9-1.7-2.9 2-1.8v-2.2l-2-1.8 1.7-2.9 2.5.9 1.9-1.1z",
  home: "M4 11l8-7 8 7v9h-5v-6H9v6H4z",
  scan: "M4 8V5a1 1 0 0 1 1-1h3M16 4h3a1 1 0 0 1 1 1v3M20 16v3a1 1 0 0 1-1 1h-3M8 20H5a1 1 0 0 1-1-1v-3M8 9v6M12 9v6M16 9v6",
  exports: "M12 15V4M8 8l4-4 4 4M5 13v6h14v-6",
  back: "M20 12H5M11 6l-6 6 6 6",
  box: "M4 8l8-4 8 4v8l-8 4-8-4zM4 8l8 4 8-4M12 12v8",
  flashlight: "M7 3h10v4l-3 4v10h-4V11L7 7zM7 7h10M12 13v2",
  noCamera: "M4 8h3l2-3h6l2 3h3v11H4zM12 10a3 3 0 1 0 0 6 3 3 0 0 0 0-6M3 3l18 18",
};

export function Icon({ name, large = false }: { name: keyof typeof PATHS; large?: boolean }) {
  return (
    <svg
      viewBox="0 0 24 24"
      fill="none"
      stroke="currentColor"
      strokeWidth={large ? 1 : 1.75}
      strokeLinecap="round"
      strokeLinejoin="round"
      aria-hidden="true"
      className={large ? "size-16 text-soft" : "size-6 shrink-0"}
    >
      <path d={PATHS[name]} />
    </svg>
  );
}
