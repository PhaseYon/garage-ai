"use client";

import { type ReactNode, useEffect, useState } from "react";
import { Button } from "./ui";

const NAME = "HP 653957-001 600GB SAS 2.5in Hard Drive New";
const PRICE = "$60";

const PIECES = [
  { label: "Brand", text: "HP" },
  { label: "Size", text: "600GB" },
  { label: "Part number", text: "653957-001" },
];

const RESEARCH = [
  "Part number looked up on the web",
  "Title, description and category written",
  "12 recent sales found",
  "1 bad match removed: sold for parts",
];

interface Scene {
  title: string;
  caption: string;
  seconds: number;
  picture: ReactNode;
}

function Appear({ after = 0, children }: { after?: number; children: ReactNode }) {
  return (
    <div className="animate-appear" style={{ animationDelay: `${after}s` }}>
      {children}
    </div>
  );
}

function Package({ className, children }: { className: string; children?: ReactNode }) {
  return (
    <span aria-hidden className={`grid shrink-0 grid-rows-2 rounded-lg bg-[#b08d62] ${className}`}>
      <span className="row-start-2 grid content-evenly rounded-sm bg-white px-[8%]">
        {children ?? (
          <>
            <span className="h-0.5 w-1/2 bg-ink" />
            <span className="h-0.5 bg-line" />
            <span className="h-0.5 w-3/4 bg-line" />
          </>
        )}
      </span>
    </span>
  );
}

function Listing({ note }: { note: string }) {
  return (
    <div className="flex items-center gap-4">
      <Package className="size-14 p-2" />
      <span className="min-w-0 flex-1">
        {NAME}
        <span className="block text-soft">{note}</span>
      </span>
      <span className="tabular-nums">{PRICE}</span>
    </div>
  );
}

const FILE = (
  <p className="mx-auto w-fit animate-send rounded-lg border border-line bg-white px-4 py-2">
    ebay-listings.csv
  </p>
);

const SCENES: Scene[] = [
  {
    title: "Photo",
    caption: "Photograph the label. Claude Haiku reads it and looks it up.",
    seconds: 8,
    picture: (
      <div className="mx-auto grid grid-cols-[auto_1fr] items-center gap-4 md:gap-6">
        <div className="relative grid h-64 w-36 place-items-center overflow-hidden rounded-3xl border-4 border-ink">
          <Package className="size-28 p-2">
            {PIECES.map(({ text }, index) => (
              <span
                key={text}
                className="w-fit animate-mark rounded-sm px-0.5 text-[0.625rem]/4 font-semibold"
                style={{ animationDelay: `${1.5 + index}s` }}
              >
                {text}
              </span>
            ))}
          </Package>
          <span className="absolute bottom-3 size-8 rounded-full border-4 border-line" />
          <span className="absolute inset-0 animate-flash bg-white opacity-0" />
        </div>
        <div className="grid gap-3">
          {PIECES.map(({ label, text }, index) => (
            <Appear key={text} after={1.7 + index}>
              <span className="block text-sm text-soft">{label}</span>
              {text}
            </Appear>
          ))}
          <Appear after={5}>
            <span className="block border-t border-line pt-3 text-sm text-soft">Found</span>
            <span className="font-semibold">Server hard drive</span>
          </Appear>
        </div>
      </div>
    ),
  },
  {
    title: "Research",
    caption: "Claude Haiku writes the listing and removes sales that don’t match.",
    seconds: 8,
    picture: (
      <ul className="grid gap-3">
        {RESEARCH.map((line, index) => (
          <li key={line}>
            <Appear after={index * 1.3}>✓ {line}</Appear>
          </li>
        ))}
      </ul>
    ),
  },
  {
    title: "Price",
    caption: "Claude Haiku picks a fair price from the sales.",
    seconds: 4,
    picture: (
      <Appear>
        <p className="text-center text-7xl/24 font-light tracking-tight tabular-nums">{PRICE}</p>
      </Appear>
    ),
  },
  {
    title: "Export",
    caption: "Download one file with every box.",
    seconds: 5,
    picture: (
      <div className="grid gap-6">
        <Listing note="Internal hard drive" />
        <p className="mx-auto w-fit rounded-full bg-accent px-6 py-3 font-medium text-white">
          Export
        </p>
        {FILE}
      </div>
    ),
  },
  {
    title: "Publish",
    caption: "Upload the file to eBay, and your boxes are for sale.",
    seconds: 0,
    picture: (
      <div className="grid gap-6">
        {FILE}
        <Appear after={2.4}>
          <div className="grid gap-3 rounded-xl border border-line p-4">
            <p className="font-semibold">Live on eBay</p>
            <Listing note="Just listed" />
          </div>
        </Appear>
      </div>
    ),
  },
];

function Walkthrough() {
  const [current, setCurrent] = useState(0);
  const [playing, setPlaying] = useState(true);
  const scene = SCENES[current];

  useEffect(() => {
    if (!playing || !scene?.seconds) return;
    const timer = setTimeout(() => setCurrent(current + 1), scene.seconds * 1000);
    return () => clearTimeout(timer);
  }, [current, playing, scene]);

  if (!scene) return null;

  const show = (index: number, play: boolean) => {
    setCurrent(index);
    setPlaying(play);
  };

  return (
    <>
      <ol className="flex justify-between gap-2">
        {SCENES.map(({ title }, index) => (
          <li key={title} className="flex-1">
            <button
              type="button"
              aria-current={index === current ? "step" : undefined}
              onClick={() => show(index, false)}
              className={`min-h-12 w-full cursor-pointer border-t-4 pt-2 text-left text-sm text-soft aria-[current]:font-semibold aria-[current]:text-ink ${index <= current ? "border-accent" : "border-fill"}`}
            >
              {title}
            </button>
          </li>
        ))}
      </ol>
      <div key={current} className="grid h-72 grid-cols-1 content-center">
        {scene.picture}
      </div>
      <p aria-live="polite" className="min-h-12 text-center">
        {scene.caption}
      </p>
      {scene.seconds ? (
        <Button className="mx-auto" onClick={() => show(current, !playing)}>
          {playing ? "Pause" : "Play"}
        </Button>
      ) : (
        <Button className="mx-auto" onClick={() => show(0, true)}>
          Play again
        </Button>
      )}
    </>
  );
}

export function ScanDemo() {
  const [started, setStarted] = useState(false);
  return (
    <section
      id="demo"
      aria-label="Demo"
      className="grid min-h-128 grid-cols-1 content-center gap-6 rounded-3xl border border-line p-6 md:p-8"
    >
      {started ? (
        <Walkthrough />
      ) : (
        <>
          <Package className="mx-auto size-40 p-4" />
          <Button variant="action" className="mx-auto" onClick={() => setStarted(true)}>
            Start demo
          </Button>
        </>
      )}
      <p className="text-center text-sm text-soft">Scripted demo with made-up data</p>
    </section>
  );
}
