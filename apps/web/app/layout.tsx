import type { Metadata, Viewport } from "next";
import localFont from "next/font/local";
import type { ReactNode } from "react";
import { FailedBoxes } from "@/components/failed-boxes";
import { Heading, Nav } from "@/components/nav";
import "./globals.css";

const ubuntuSans = localFont({ src: "./fonts/ubuntu-sans.ttf", weight: "100 800" });

export const metadata: Metadata = { title: "Garage eBay" };

export const viewport: Viewport = { viewportFit: "cover", themeColor: "#ffffff" };

export default function RootLayout({ children }: { children: ReactNode }) {
  return (
    <html lang="en" className={ubuntuSans.className}>
      <body className="relative mx-auto flex min-h-dvh max-w-6xl flex-col pb-[calc(4rem+env(safe-area-inset-bottom))] md:px-12 md:pb-0">
        <Nav />
        <Heading />
        <FailedBoxes />
        <main className="flex flex-1 flex-col md:grid md:grid-cols-[minmax(0,1fr)_12rem] md:items-start md:gap-x-16 md:py-12">
          {children}
        </main>
      </body>
    </html>
  );
}
