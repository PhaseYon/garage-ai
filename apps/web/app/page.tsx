import Link from "next/link";
import { ScanDemo } from "@/components/scan-demo";
import { SignUpButton } from "@/components/sign-up-button";
import { OutsideLink } from "@/components/ui";

export default function HomePage() {
  return (
    <div className="mx-auto flex min-h-dvh max-w-6xl flex-col px-8 md:px-12">
      <header className="flex h-24 items-center justify-between">
        <span className="text-xl font-semibold">Garage AI</span>
        <Link href="/login" className="grid min-h-12 place-items-center px-3 font-semibold">
          Log in
        </Link>
      </header>
      <main className="grid flex-1 content-start gap-12 py-12 lg:grid-cols-2 lg:gap-16">
        <section className="grid content-start justify-items-start gap-8">
          <h1 className="text-5xl/14 lg:text-6xl/18">From a box in the garage to an eBay listing</h1>
          <p className="max-w-xl text-xl text-soft">
            Photograph the label. An AI agent finds out what it is, what it sells for, and writes the listing.
          </p>
          <SignUpButton />
        </section>
        <ScanDemo />
      </main>
      <footer className="flex flex-wrap justify-end gap-4 py-8 text-soft">
        <OutsideLink href="https://github.com/PhaseYon/garage-ai">Code on GitHub</OutsideLink>
      </footer>
    </div>
  );
}
