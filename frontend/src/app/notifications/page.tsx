"use client";

import Link from "next/link";
import { ArrowLeft, Settings } from "lucide-react";
import { SidebarNav } from "@/components/layout/sidebar-nav";
import { AccountActionContainer } from "@/features/auth";
import { MobileBottomNav } from "@/components/layout/mobile-bottom-nav";
import { NotificationsContainer } from "@/features/notifications";

export default function NotificationsPage() {
  return (
    <div className="flex min-h-screen bg-background text-foreground pb-[calc(4.5rem+env(safe-area-inset-bottom,0px))] md:pb-0">
      {/* 1. Desktop Sidebar */}
      <SidebarNav accountAction={<AccountActionContainer />} />

      {/* 2. Main Notification Feed Canvas */}
      <div className="flex-1 flex flex-col min-w-0 w-full">
        {/* Sticky Mobile/Desktop Top Header */}
        <header className="sticky top-0 z-30 h-16 px-4 sm:px-6 lg:px-8 bg-background/95 backdrop-blur-md border-b border-border/40 flex items-center gap-3">
          <Link
            href="/feed"
            aria-label="Back to feed"
            className="w-9 h-9 rounded-full bg-secondary/80 hover:bg-secondary text-foreground flex items-center justify-center transition-colors cursor-pointer"
          >
            <ArrowLeft className="w-5 h-5" />
          </Link>
          <h1 className="font-heading font-black text-xl text-foreground tracking-tight">
            Notifications
          </h1>
          {/* Phones have no sidebar to open the settings from. */}
          <Link
            href="/settings"
            aria-label="Settings"
            className="ml-auto flex size-9 cursor-pointer items-center justify-center rounded-full bg-secondary/80 text-foreground transition-colors hover:bg-secondary md:hidden"
          >
            <Settings aria-hidden="true" className="size-5" />
          </Link>
        </header>

        {/* Full-width stretch from left edge to right edge with side margin */}
        <main className="flex-1 w-full px-4 sm:px-6 lg:px-8 py-3">
          <NotificationsContainer isFullPage />
        </main>
      </div>

      {/* 3. Mobile Bottom Navigation */}
      <MobileBottomNav />
    </div>
  );
}

