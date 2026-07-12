import { Cinzel, Montserrat } from "next/font/google";
import "./globals.css";
import type { Metadata } from "next";

const cinzel = Cinzel({
  subsets: ["latin"],
  variable: "--font-cinzel",
  display: "swap",
});

const montserrat = Montserrat({
  subsets: ["latin"],
  variable: "--font-montserrat",
  display: "swap",
});

export const metadata: Metadata = {
  title: "PoE2 Build Planner & Optimizer",
  description:
    "Create and optimize Path of Exile 2 manual character builds with trade recommender suggestions.",
};

export default function RootLayout({ children }: { children: React.ReactNode }) {
  return (
    <html lang="en" className={`${cinzel.variable} ${montserrat.variable}`}>
      <body>{children}</body>
    </html>
  );
}
