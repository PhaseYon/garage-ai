import { SignUp } from "@clerk/nextjs";
import Link from "next/link";
import { redirect } from "next/navigation";
import { linkClass } from "@/components/ui";
import { LOCAL } from "@/lib/auth";

export default function JoinPage() {
  if (LOCAL) redirect("/boxes");
  return (
    <main className="mx-auto grid min-h-dvh max-w-md content-center justify-items-center gap-8 px-8 py-12 text-center">
      <div className="grid gap-2">
        <h1>You’re invited to Garage AI</h1>
        <p className="text-soft">
          Use the email address the invite was sent to. Then you’ll see the garage you were invited to.
        </p>
      </div>
      <SignUp routing="hash" signInUrl="/login" fallbackRedirectUrl="/boxes" />
      <Link href="/login" className={linkClass}>
        I already have an account
      </Link>
    </main>
  );
}
