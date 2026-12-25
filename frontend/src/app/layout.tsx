import type { Metadata, Viewport } from "next";
import "../styles/globals.css";

export const metadata: Metadata = {
  title: "PAAKGHAR (পাকঘৰ) — The Complete Restaurant Operating System",
  description: "Multi-tenant Restaurant Management, QR Ordering, POS, KDS & Inventory SaaS by Jajabor AI.",
  manifest: "/manifest.json",
};

export const viewport: Viewport = {
  themeColor: "#123D32",
  width: "device-width",
  initialScale: 1,
};

export default function RootLayout({ children }: { children: React.ReactNode }) {
  return (
    <html lang="en">
      <body className="min-h-screen bg-[#F4EBDD] text-[#202923] antialiased">
        {children}
      </body>
    </html>
  );
}

