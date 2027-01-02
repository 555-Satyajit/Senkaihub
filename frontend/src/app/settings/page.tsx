import { Suspense } from "react";
import type { Metadata } from "next";
import { MobileBottomNav } from "@/components/layout/mobile-bottom-nav";
import { SidebarNav } from "@/components/layout/sidebar-nav";
import { TopHeader } from "@/components/layout/top-header";
import { SettingsSkeleton } from "@/components/settings/settings-skeleton";
import { AccountActionContainer } from "@/features/auth";
import { SettingsContainer } from "@/features/settings";

export const metadata: Metadata = { title: "Settings | SenkaiHub" };

export default function SettingsPage() {
  return (
    <div className="flex min-h-screen bg-background text-foreground pb-[calc(4.5rem+env(safe-area-inset-bottom,0px))] md:pb-0">
      <SidebarNav accountAction={<AccountActionContainer />} />

      <div className="flex min-w-0 flex-1 flex-col">
        <div className="hidden md:block">
          <TopHeader />
        </div>
        <main className="mx-auto w-full max-w-[1720px] flex-1 px-3 py-4 sm:px-6 sm:py-6 lg:px-8 xl:px-10">
          <Suspense fallback={<SettingsSkeleton />}>
            <SettingsContainer />
          </Suspense>
        </main>
      </div>

      <MobileBottomNav />
    </div>
  );
}
