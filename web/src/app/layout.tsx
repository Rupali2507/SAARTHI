import type { Metadata, Viewport } from "next";
import { ApiStatus } from "@/components/ApiStatus";
import { ContrastApplier } from "@/components/ContrastApplier";
import { Header } from "@/components/Header";
import { OfflineBanner } from "@/components/OfflineBanner";
import "./globals.css";

export const metadata: Metadata = {
  title: "SAARTHI",
  description: "A voice-and-vision copilot that guides field workers through a task checklist.",
  icons: { icon: "/icons/icon-192.png", apple: "/icons/icon-192.png" },
  appleWebApp: { capable: true, title: "SAARTHI", statusBarStyle: "default" },
};

export const viewport: Viewport = {
  width: "device-width",
  initialScale: 1,
  themeColor: "#191919",
};

export default function RootLayout({ children }: { children: React.ReactNode }) {
  return (
    <html lang="en" className="h-full antialiased">
      <body className="flex min-h-full flex-col">
        <a href="#content" className="btn sr-only focus:not-sr-only">
          Skip to content
        </a>
        <ContrastApplier />
        <OfflineBanner />
        <Header />
        <div id="content" tabIndex={-1} className="flex-1">{children}</div>
        <ApiStatus />
      </body>
    </html>
  );
}
