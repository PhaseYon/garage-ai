import Link from "next/link";
import { SignUpButton } from "@/components/sign-up-button";
import { OutsideLink } from "@/components/ui";
import { DEMO_URL } from "@/lib/auth";

const STEPS = [
  ["Scan", "Point your phone at the barcode and take a photo."],
  ["Price", "Claude finds recent eBay sales, drops the bad matches and picks a fair price."],
  ["Approve", "You check the price and the listing. Nothing goes out without your yes."],
  ["Sell", "Download one file with every approved box and upload it to eBay."],
];

const mainLink =
  "inline-flex min-h-14 items-center rounded-full bg-accent px-8 text-xl font-medium text-white";

export default function HomePage() {
  return (
    <div className="mx-auto flex min-h-dvh max-w-6xl flex-col px-8 md:px-12">
      <header className="flex h-24 items-center justify-between">
        <span className="text-xl font-semibold">Garage AI</span>
        <Link href="/login" className="grid min-h-12 place-items-center px-3 font-semibold">
          Log in
        </Link>
      </header>
      <main className="flex flex-1 flex-col justify-center gap-16 py-12 md:gap-24">
        <section className="grid justify-items-start gap-8">
          <h1 className="max-w-3xl text-5xl/14 md:text-7xl/20">From a box in the garage to an eBay listing</h1>
          <p className="max-w-xl text-xl text-soft">
            Scan a barcode. An AI agent finds out what it is, what it sells for, and writes the listing.
          </p>
          <div className="flex flex-wrap items-center gap-4">
            <a href={DEMO_URL} className={mainLink}>
              Try the demo
            </a>
            <SignUpButton />
          </div>
        </section>
        <ol className="grid gap-8 md:grid-cols-4">
          {STEPS.map(([title, text], index) => (
            <li key={title} className="border-t border-line pt-4">
              <h2>
                {index + 1}. {title}
              </h2>
              <p className="text-soft">{text}</p>
            </li>
          ))}
        </ol>
      </main>
      <footer className="flex flex-wrap justify-between gap-4 py-8 text-soft">
        <span>The demo uses made-up boxes and scripted AI answers.</span>
        <OutsideLink href="https://github.com/PhaseYon/garage-ai">Code on GitHub</OutsideLink>
      </footer>
    </div>
  );
}
