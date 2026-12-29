import { SignIn } from "@clerk/nextjs";
import Link from "next/link";
import { redirect } from "next/navigation";
import { SignUpButton } from "@/components/sign-up-button";
import { linkClass } from "@/components/ui";
import { LOCAL } from "@/lib/auth";

export default function LoginPage() {
  if (LOCAL) redirect("/boxes");
  return (
    <main className="mx-auto grid min-h-dvh max-w-md content-center justify-items-center gap-8 px-8 py-12">
      <h1>Log in to Garage AI</h1>
      <SignIn routing="hash" withSignUp={false} fallbackRedirectUrl="/boxes" />
      <SignUpButton />
      <Link href="/" className={linkClass}>
        Back to the homepage
      </Link>
    </main>
  );
}
