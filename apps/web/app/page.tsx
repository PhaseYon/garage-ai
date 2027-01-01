import Image from "next/image";
import type { ReactNode } from "react";
import computer from "@/app/pictures/computer.webp";
import phone from "@/app/pictures/phone.webp";
import { Icon } from "@/components/icon";
import { ScanDemo } from "@/components/scan-demo";
import { SignUpButton } from "@/components/sign-up-button";
import { ButtonLink, OutsideLink } from "@/components/ui";

const CODE = "https://github.com/PhaseYon/garage-ai";

const JOBS = [
  {
    who: "Claude reads and judges",
    jobs: [
      "Reads the label",
      "Writes the title and description",
      "Throws out sales that don’t match",
      "Decides the market price, and says why",
    ],
  },
  {
    who: "Plain code does the math",
    jobs: [
      "Takes off your discount",
      "Works out eBay’s fees",
      "Looks up the postage in USPS’s price list",
      "Builds the file in eBay’s own format",
    ],
  },
  {
    who: "You decide",
    jobs: [
      "Change anything before it’s exported",
      "Upload the file yourself",
      "Delete a listing before it goes live",
      "Say who else can use your garage",
    ],
  },
];

const QUESTIONS = [
  {
    question: "How long does a scan take?",
    answer:
      "As long as two photos: one of the label, one of the closed box. You don’t wait for the price, so you can start the next box right away.",
  },
  {
    question: "How long until I see a price?",
    answer:
      "Usually about half a minute. It happens in the background, and you can close the app once the photos are sent.",
  },
  {
    question: "What do I do once it’s priced?",
    answer:
      "Press Export, then upload the file to eBay Seller Hub. It’s one file whether you scanned 1 box or 100, and the title, price, photos and description are already in it.",
  },
  {
    question: "Am I charged for anything?",
    answer: "No. Garage AI is invite only right now, and the people who are invited don’t pay a thing.",
  },
  {
    question: "Which browsers work?",
    answer:
      "Any up-to-date one, on a phone or a computer, with nothing to install. It’s tested in Chrome and Firefox. Phones use the camera, and computers upload photos.",
  },
  {
    question: "Does it touch my eBay account?",
    answer:
      "No. It never asks for your eBay password and never posts for you. You upload the file, and the listings are set to go live about a day after you export them.",
  },
  {
    question: "What if it gets something wrong?",
    answer:
      "Every box shows the sales behind its price, so you can check. You can change anything by hand, or press Retry pricing to start over from the same label and compare the two answers.",
  },
  {
    question: "What can it price?",
    answer:
      "Anything with a name or a part number that people also sell online. It’s been used most on sealed printer and computer parts.",
  },
  {
    question: "Who can see my boxes?",
    answer:
      "Only the people you invite. Label photos stay private. The photo of the closed box goes on your eBay listing.",
  },
];

function Section({ title, text, children }: { title: string; text?: string; children: ReactNode }) {
  return (
    <section className="grid grid-cols-1 gap-10 lg:gap-14">
      <div className="grid gap-4">
        <h2 className="max-w-3xl text-4xl/11 text-balance lg:text-5xl/14">{title}</h2>
        {text && <p className="max-w-2xl text-soft lg:text-xl/8">{text}</p>}
      </div>
      {children}
    </section>
  );
}

export default function HomePage() {
  return (
    <div className="mx-auto max-w-7xl px-5 md:px-10">
      <header className="flex h-20 items-center justify-between md:h-24">
        <span className="text-xl font-semibold">Garage AI</span>
        <ButtonLink href="/login">Log in</ButtonLink>
      </header>
      <main className="grid grid-cols-1 gap-24 pb-24 lg:gap-36">
        <div className="grid grid-cols-1 gap-12 pt-8 lg:gap-16 lg:pt-14">
          <div className="grid items-end gap-x-16 gap-y-6 lg:grid-cols-[minmax(0,1fr)_22rem]">
            <h1 className="text-[2.75rem]/12 tracking-tight text-balance md:text-7xl/19 lg:text-[5.5rem]/23">
              From a box in the garage to a listing on eBay
            </h1>
            <div className="grid justify-items-start gap-6">
              <p className="text-lg/7 text-soft lg:text-xl/8">
                Take a photo of the label. Garage AI works out what’s inside, what it sells for, and writes
                the listing.
              </p>
              <ButtonLink href="#demo" variant="action">
                Watch one box
              </ButtonLink>
            </div>
          </div>
          <ScanDemo />
        </div>

        <Section
          title="A garage full of boxes, and one thing to do next"
          text="Home shows what needs you now: what to ship first, what’s ready to export, what’s missing a detail. Every box keeps its number, its shelf and its stage until it’s shipped."
        >
          <div className="relative grid md:pb-28">
            <Image
              src={computer}
              alt="The dashboard on a computer, with money made, the next boxes to ship and export, and a list of every box"
              sizes="(min-width: 80rem) 75rem, 100vw"
              className="rounded-2xl border border-line/40 max-md:hidden lg:rounded-3xl"
            />
            <Image
              src={phone}
              alt="The same dashboard on a phone"
              sizes="(min-width: 48rem) 16rem, 20rem"
              className="mx-auto w-full max-w-80 rounded-[2.5rem] border-8 border-ink bg-white md:absolute md:right-8 md:bottom-0 md:w-48 lg:right-12 lg:w-60 lg:shadow-[0_1.5rem_4rem_#00000033]"
            />
          </div>
          <p className="text-soft">The real app, filled with made-up boxes.</p>
        </Section>

        <Section
          title="AI for the judgment, plain code for the money"
          text="A language model is good at telling a working drive from a broken one. It isn’t a calculator, so it never does the math."
        >
          <div className="grid gap-10 lg:grid-cols-3 lg:gap-12">
            {JOBS.map(({ who, jobs }) => (
              <div key={who}>
                <h3 className="pb-3 text-lg">{who}</h3>
                <ul>
                  {jobs.map((job) => (
                    <li key={job} className="border-t border-line/40 py-3">
                      {job}
                    </li>
                  ))}
                </ul>
              </div>
            ))}
          </div>
          <p>
            <OutsideLink href={`${CODE}/blob/main/ARCHITECTURE.md`}>See how it’s built</OutsideLink>
          </p>
        </Section>

        <section className="grid gap-x-16 gap-y-8 lg:grid-cols-[20rem_minmax(0,1fr)]">
          <h2 className="text-4xl/11 lg:text-5xl/14">Questions</h2>
          <div className="border-b border-line/40">
            {QUESTIONS.map(({ question, answer }) => (
              <details key={question} className="group border-t border-line/40">
                <summary className="flex min-h-16 cursor-pointer list-none items-center justify-between gap-6 py-4 text-lg/6 hover:text-accent lg:text-xl/7 [&::-webkit-details-marker]:hidden">
                  {question}
                  <Icon name="down" className="size-5 transition-transform group-open:rotate-180" />
                </summary>
                <p className="max-w-2xl pb-6 text-soft">{answer}</p>
              </details>
            ))}
          </div>
        </section>

        <section className="grid justify-items-start gap-6 rounded-4xl bg-tint p-8 md:p-14">
          <h2 className="max-w-2xl text-4xl/11 text-balance lg:text-5xl/14">
            Invite only for now
          </h2>
          <div className="flex flex-wrap gap-3">
            <ButtonLink href="/login" variant="action">
              Log in
            </ButtonLink>
            <SignUpButton variant="card" />
          </div>
        </section>
      </main>
      <footer className="flex flex-wrap items-center justify-between gap-4 border-t border-line/40 py-8 text-soft">
        <span>Garage AI isn’t part of eBay or USPS.</span>
        <OutsideLink href={CODE}>Code on GitHub</OutsideLink>
      </footer>
    </div>
  );
}
