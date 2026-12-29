import Link from "next/link";
import { linkClass } from "@/components/ui";

export default function NotFound() {
  return (
    <main className="grid min-h-dvh place-content-center justify-items-center gap-4 px-8">
      <h1>Page not found</h1>
      <Link href="/" className={linkClass}>
        Go to the homepage
      </Link>
    </main>
  );
}
