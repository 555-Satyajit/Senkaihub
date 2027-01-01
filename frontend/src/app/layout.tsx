import type { Metadata } from "next";
import "./globals.css";
import { QueryProvider } from "@/providers/query-provider";
import { Toaster } from "@/components/ui/toast";
import { TooltipProvider } from "@/components/ui/tooltip";
import { OnboardingGuard } from "@/features/auth";
import { ClanRealtimeListener } from "@/features/clans/containers/ClanRealtimeListener";
import { NotificationListener } from "@/features/notifications";
import { RealtimeProvider } from "@/features/realtime";

export const metadata: Metadata = {
  title: "SenkaiHub — Anime Clan Social Platform",
  description: "Join clans, unlock progress-gated spoiler vaults, and compete in Clan Wars.",
};

export const viewport = {
  width: "device-width",
  initialScale: 1,
  maximumScale: 1,
  viewportFit: "cover",
  interactiveWidget: "resizes-content",
};

export default function RootLayout({
  children,
}: Readonly<{
  children: React.ReactNode;
}>) {
  return (
    <html lang="en" className="dark">
      <body className="antialiased min-h-screen bg-background text-foreground font-sans">
        <QueryProvider>
          <OnboardingGuard />
          <RealtimeProvider>
            <NotificationListener />
            <ClanRealtimeListener />
            <TooltipProvider delay={200}>
              <Toaster>{children}</Toaster>
            </TooltipProvider>
          </RealtimeProvider>
        </QueryProvider>
      </body>
    </html>
  );
}
