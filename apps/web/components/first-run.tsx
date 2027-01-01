import Link from "next/link";
import { buttonClass } from "./ui";

const STEPS = [
  ["Scan", "Photograph the label, then the closed box. It takes about ten seconds."],
  ["Check", "The app works out what it is, finds a price and writes the listing."],
  ["Export", "Download one file with every ready box, and upload it to eBay."],
  ["Get paid", "Mark boxes sold and shipped here, and watch what you’ve made go up."],
];

export function FirstRun({ canEdit }: { canEdit: boolean }) {
  return (
    <section className="grid justify-items-start gap-8 py-4">
      <h2 className="text-3xl/10">
        {canEdit ? "Turn your first box into money" : "There are no boxes here yet"}
      </h2>
      {canEdit && (
        <>
          <ol className="grid gap-6 md:grid-cols-2 lg:grid-cols-4">
            {STEPS.map(([title, text], index) => (
              <li key={title} className="grid grid-cols-[2.5rem_1fr] lg:grid-cols-1 lg:gap-2">
                <span aria-hidden="true" className="text-3xl font-light text-accent">
                  {index + 1}
                </span>
                <span>
                  <h3>{title}</h3>
                  <span className="text-soft">{text}</span>
                </span>
              </li>
            ))}
          </ol>
          <Link href="/scan" className={buttonClass("action")}>
            Scan a box
          </Link>
        </>
      )}
    </section>
  );
}
