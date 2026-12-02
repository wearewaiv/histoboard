/**
 * Root Layout
 *
 * Wraps all pages with the site Header, Footer, global styles (Inter font,
 * Tailwind CSS), and a restrained Waiv palette. Defines site-wide metadata
 * (title, description, OpenGraph).
 */

import type { Metadata } from "next";
import { Inter } from "next/font/google";
import "./globals.css";
import { Header } from "@/components/layout/Header";
import { Footer } from "@/components/layout/Footer";

const inter = Inter({ subsets: ["latin"] });

export const metadata: Metadata = {
  title: "Histoboard - Pathology Foundation Model Benchmarks",
  description:
    "A centralized dashboard for comparing pathology foundation model performance across multiple benchmarks",
};

export default function RootLayout({
  children,
}: {
  children: React.ReactNode;
}) {
  return (
    <html lang="en">
      <body className={inter.className}>
        <div className="relative flex min-h-screen flex-col z-10">
          <Header />
          <a className="skip-link" href="#main-content">Skip to content</a>
          <main id="main-content" className="flex-1">{children}</main>
          <Footer />
        </div>
      </body>
    </html>
  );
}
