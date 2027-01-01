"use client";

import { type ReactNode, useEffect, useRef, useState } from "react";
import { Icon } from "./icon";
import { Barcode, Phone, SampleBox } from "./sample-box";

const NAME = "HP 653957-001 600GB SAS 2.5in Hard Drive New";
const PRICE = "$60";
const FOUND = [
  ["Brand", "HP"],
  ["Part number", "653957-001"],
  ["Size", "600GB SAS 2.5in"],
] as const;
const LISTING = [
  ["Condition", "New sealed"],
  ["Category", "Hard drives"],
  ["Shipping you pay", "About $12.13"],
] as const;
const LOWEST = 20;
const HIGHEST = 95;
const MARKET = 75;
const BAD_SALE = 29;
const SALES: [price: number, height: number][] = [
  [60, 0],
  [66, 0],
  [69, 1],
  [71, 0],
  [72, 2],
  [75, 1],
  [77, 0],
  [78, 2],
  [81, 1],
  [83, 0],
  [90, 0],
];

const along = (price: number) => `${((price - LOWEST) / (HIGHEST - LOWEST)) * 100}%`;

function Appear({
  after = 0,
  className = "",
  children,
}: {
  after?: number;
  className?: string;
  children: ReactNode;
}) {
  return (
    <div className={`animate-appear ${className}`} style={{ animationDelay: `${after}s` }}>
      {children}
    </div>
  );
}

function CameraScene() {
  return (
    <div className="flex h-full flex-col bg-white p-3">
      <div className="relative grid flex-1 place-items-center overflow-hidden rounded-3xl bg-[#d9dce2]">
        <span className="absolute inset-x-0 bottom-0 h-2/5 bg-[#c3c7cf]" />
        <SampleBox className="relative w-52 animate-focus" />
        <span className="absolute inset-0 animate-flash bg-white opacity-0" />
      </div>
      <p className="pt-4 text-center text-lg font-light">Photograph the label</p>
      <span className="mx-auto mt-3 mb-4 grid size-16 animate-press place-items-center rounded-full border-4 border-accent">
        <span className="size-11 rounded-full bg-accent" />
      </span>
    </div>
  );
}

function LabelScene() {
  return (
    <div className="flex h-full flex-col justify-between bg-[#c9a06c]">
      <div className="mx-4 mt-16 grid gap-2.5 rounded-md bg-white p-4 shadow-sm">
        <span className="w-fit animate-mark rounded px-1 text-2xl font-bold [animation-delay:0.8s]">
          HP
        </span>
        <span className="w-fit animate-mark rounded px-1 text-lg font-semibold tabular-nums [animation-delay:1.6s]">
          653957-001
        </span>
        <span className="w-fit animate-mark rounded px-1 [animation-delay:2.4s]">600GB SAS 2.5in</span>
        <Barcode className="mt-1 h-12" />
      </div>
      <div className="grid animate-slide gap-3 rounded-t-3xl bg-white p-5 pb-8">
        {FOUND.map(([name, value], index) => (
          <Appear key={name} after={1 + index * 0.8} className="flex justify-between gap-3">
            <span className="text-soft">{name}</span>
            {value}
          </Appear>
        ))}
        <Appear after={3.8} className="border-t border-line/40 pt-3">
          <span className="block text-soft">It’s a</span>
          <span className="text-xl font-light">Server hard drive</span>
        </Appear>
      </div>
    </div>
  );
}

function SalesScene() {
  return (
    <div className="flex h-full flex-col justify-center gap-8 px-5">
      <div>
        <p className="text-soft">Recent sales</p>
        <p className="text-4xl font-light">12 found</p>
      </div>
      <div className="relative h-32 border-b border-line">
        {SALES.map(([price, height], index) => (
          <span
            key={price}
            className="absolute size-4 -translate-x-1/2 animate-drop rounded-full bg-accent"
            style={{
              left: along(price),
              bottom: `${height * 1.1 + 0.25}rem`,
              animationDelay: `${0.4 + index * 0.13}s`,
            }}
          />
        ))}
        <span
          className="absolute bottom-1.5 size-3.5 -translate-x-1/2 animate-drop rounded-full border-2 border-line [animation-delay:1s]"
          style={{ left: along(BAD_SALE) }}
        />
        <Appear after={3} className="absolute bottom-8 left-0 text-sm/4">
          For parts,
          <br />
          not counted
        </Appear>
        <span
          className="absolute inset-y-0 w-px animate-appear bg-ink [animation-delay:4.6s]"
          style={{ left: along(MARKET) }}
        />
      </div>
      <Appear after={4.6} className="-mt-3">
        <p className="text-soft">Market price</p>
        <p className="text-6xl font-light tracking-tight">${MARKET}</p>
      </Appear>
    </div>
  );
}

function ReadyScene() {
  return (
    <div className="flex h-full flex-col gap-3 px-5 pt-5 pb-4">
      <div className="grid h-28 shrink-0 place-items-center rounded-2xl bg-fill">
        <SampleBox className="h-24" />
      </div>
      <Appear>
        <p className="text-lg/6 font-light">{NAME}</p>
      </Appear>
      <Appear after={0.5}>
        <p className="text-6xl font-light tracking-tight">{PRICE}</p>
        <p className="pt-1 text-sm/4.5">You’d make about $38.82 after eBay’s fees and shipping</p>
      </Appear>
      <dl className="grid">
        {LISTING.map(([name, value], index) => (
          <Appear
            key={name}
            after={1.2 + index * 0.5}
            className="flex justify-between border-b border-fill py-1.5 text-sm/5"
          >
            <dt className="text-soft">{name}</dt>
            <dd>{value}</dd>
          </Appear>
        ))}
      </dl>
      <span className="mt-auto grid h-12 shrink-0 animate-press place-items-center rounded-full bg-accent font-medium text-white [animation-delay:3.8s]">
        Export
      </span>
    </div>
  );
}

function EbayScene() {
  return (
    <div className="flex h-full flex-col justify-center gap-6 bg-fill px-4">
      <div className="mx-auto grid w-52 animate-send gap-1 rounded-2xl bg-white p-4 text-center">
        <Icon name="exports" className="mx-auto size-8 text-accent" />
        <span className="font-medium">ebay-batch-7.csv</span>
        <span className="text-sm text-soft">12 boxes, one file</span>
      </div>
      <Appear after={2.2} className="grid gap-3 rounded-2xl bg-white p-4">
        <p className="flex items-center gap-2 font-medium text-accent">
          <Icon name="check" className="size-5" />
          Scheduled on eBay
        </p>
        <div className="flex items-center gap-3">
          <SampleBox className="w-16 shrink-0 rounded-lg bg-fill p-1" />
          <span className="line-clamp-2 min-w-0 text-sm/5">{NAME}</span>
        </div>
        <p className="flex justify-between border-t border-fill pt-3">
          <span className="text-soft">Goes live tomorrow</span>
          {PRICE}
        </p>
      </Appear>
      <Appear after={3.2} className="text-center text-sm text-soft">
        and the 11 others in the file
      </Appear>
    </div>
  );
}

const SCENES = [
  {
    name: "Photo",
    title: "Photograph the label",
    text: "No label? Type the name. Then write a number on the box, so you can find it when it sells.",
    seconds: 5,
    screen: <CameraScene />,
  },
  {
    name: "Label",
    title: "Claude works out what it is",
    text: "It reads the brand and part number, and searches the web for what the label leaves out.",
    seconds: 7,
    screen: <LabelScene />,
  },
  {
    name: "Sales",
    title: "It checks what people really paid",
    text: "Broken ones, wrong models and bundles don’t count. You can open every sale behind a price.",
    seconds: 8,
    screen: <SalesScene />,
  },
  {
    name: "Listing",
    title: "The listing is written for you",
    text: "Title, description, category and price. Here that’s 20% under the market, and you choose the discount.",
    seconds: 7,
    screen: <ReadyScene />,
  },
  {
    name: "eBay",
    title: "Every box goes up in one file",
    text: "Upload it to eBay yourself. Listings go live a day later, so there’s time to stop one.",
    seconds: 7,
    screen: <EbayScene />,
  },
];

export function ScanDemo() {
  const [current, setCurrent] = useState(0);
  const [isPlaying, setIsPlaying] = useState(false);
  const [round, setRound] = useState(0);
  const stage = useRef<HTMLElement>(null);
  const scene = SCENES[current];
  const isOver = current === SCENES.length - 1 && !isPlaying;

  useEffect(() => {
    if (!stage.current) return;
    const watcher = new IntersectionObserver(
      ([stageSeen]) => {
        if (!stageSeen?.isIntersecting) return;
        setIsPlaying(true);
        watcher.disconnect();
      },
      { threshold: 0.2 },
    );
    watcher.observe(stage.current);
    return () => watcher.disconnect();
  }, []);

  if (!scene) return null;

  const show = (index: number) => {
    setCurrent(index);
    setRound(round + 1);
    setIsPlaying(true);
  };
  const finish = () => {
    if (current === SCENES.length - 1) setIsPlaying(false);
    else show(current + 1);
  };
  const press = () => {
    if (isOver) show(0);
    else setIsPlaying(!isPlaying);
  };

  return (
    <section
      ref={stage}
      aria-label="Demo"
      className="grid grid-cols-1 gap-x-8 gap-y-5 overflow-hidden rounded-4xl bg-accent p-5 text-white md:p-10 lg:grid-cols-[minmax(0,1fr)_auto] lg:grid-rows-[1fr_auto] lg:gap-y-0 lg:px-14 lg:pr-20"
    >
      <div aria-live="polite" className="min-h-40 max-lg:order-1 md:min-h-28">
        <div key={current} className="animate-appear">
          <h2 className="max-w-xl text-3xl/9 text-balance lg:text-6xl/17">{scene.title}</h2>
          <p className="max-w-md pt-3 text-white/80 lg:pt-6 lg:text-xl/8">{scene.text}</p>
        </div>
      </div>
      <div
        key={round}
        data-paused={isPlaying ? undefined : ""}
        className="demo-clock contents"
      >
        <div className="demo-phone flex justify-center lg:row-span-2">
          <Phone>{scene.screen}</Phone>
        </div>
        <div className="grid gap-3 self-end max-lg:order-2">
          <ol className="flex gap-2">
            {SCENES.map(({ name, seconds }, index) => (
              <li key={name} className="flex-1">
                <button
                  type="button"
                  aria-current={index === current ? "step" : undefined}
                  className="grid min-h-12 w-full cursor-pointer content-start gap-2 pt-3 text-left text-sm text-white/80 hover:text-white aria-[current]:font-semibold aria-[current]:text-white"
                  onClick={() => show(index)}
                >
                  <span className="h-1 overflow-hidden rounded-full bg-white/25">
                    {index <= current && (
                      <span
                        className={`block h-full rounded-full bg-white ${index === current ? "origin-left animate-fill" : ""}`}
                        style={{ animationDuration: `${seconds}s` }}
                        onAnimationEnd={finish}
                      />
                    )}
                  </span>
                  {name}
                </button>
              </li>
            ))}
          </ol>
          <div className="flex items-center justify-between gap-4 text-sm text-white/80">
            <button
              type="button"
              className="-ml-3 flex min-h-12 cursor-pointer items-center gap-2 rounded-full px-3 hover:bg-white/10 hover:text-white motion-reduce:hidden"
              onClick={press}
            >
              <Icon name={isPlaying ? "pause" : "play"} className="size-5" />
              {isPlaying ? "Pause" : isOver ? "Play again" : "Play"}
            </button>
            Made-up example
          </div>
        </div>
      </div>
    </section>
  );
}
