import { ClerkProvider } from "@clerk/nextjs";
import type { Metadata, Viewport } from "next";
import localFont from "next/font/local";
import type { ReactNode } from "react";
import { LOCAL } from "@/lib/auth";
import "./globals.css";

const ubuntuSans = localFont({ src: "./fonts/ubuntu-sans.ttf", weight: "100 800" });

export const metadata: Metadata = {
  title: "Garage AI",
  description: "Scan a box and get a priced eBay listing.",
};

export const viewport: Viewport = { viewportFit: "cover", themeColor: "#ffffff" };

export default function RootLayout({ children }: { children: ReactNode }) {
  return (
    <html lang="en" className={ubuntuSans.className}>
      <body>{LOCAL ? children : <ClerkProvider signInUrl="/login">{children}</ClerkProvider>}</body>
    </html>
  );
}
