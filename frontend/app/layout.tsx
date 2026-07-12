import "./globals.css";
import type { Metadata } from "next";

export const metadata: Metadata = {
  title: "PoE2 Build Planner & Optimizer",
  description:
    "Create and optimize Path of Exile 2 manual character builds with trade recommender suggestions.",
};

export default function RootLayout({ children }: { children: React.ReactNode }) {
  return (
    <html lang="en">
      <body>{children}</body>
    </html>
  );
}
