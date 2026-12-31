import { Suspense } from "react";
import type { Metadata } from "next";
import { SidebarNav } from "@/components/layout/sidebar-nav";
import { AccountActionContainer } from "@/features/auth";
import { TopHeader } from "@/components/layout/top-header";
import { MobileBottomNav } from "@/components/layout/mobile-bottom-nav";
import { ClanDirectoryContainer, ClanDirectorySkeleton, ClanMessage } from "@/features/clans";
import { FeatureGate } from "@/features/flags/components/FeatureGate";

export const metadata: Metadata = {
  title: "Clans | SenkaiHub",
  description: "Find a clan to join on SenkaiHub.",
};

export default function ClansPage() {
  return (
    <div className="flex min-h-screen bg-background text-foreground pb-[calc(4.5rem+env(safe-area-inset-bottom,0px))] md:pb-0">
      <SidebarNav accountAction={<AccountActionContainer />} />

      <div className="flex min-w-0 flex-1 flex-col">
        <TopHeader />

        <main className="mx-auto w-full max-w-[1720px] flex-1 px-3 py-4 sm:px-6 sm:py-6 lg:px-8 xl:px-10">
          <FeatureGate
            flag="clans"
            fallback={<ClanMessage title="Clans are switched off" text="Check back later." />}
          >
            {/* The container reads the filters from the URL, which needs a boundary in a static page. */}
            <Suspense fallback={<ClanDirectorySkeleton />}>
              <ClanDirectoryContainer />
            </Suspense>
          </FeatureGate>
        </main>
      </div>

      <MobileBottomNav />
    </div>
  );
}
