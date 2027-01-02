import { Suspense } from "react";
import type { Metadata } from "next";
import { MobileBottomNav } from "@/components/layout/mobile-bottom-nav";
import { SidebarNav } from "@/components/layout/sidebar-nav";
import { TopHeader } from "@/components/layout/top-header";
import { AccountActionContainer } from "@/features/auth";
import { ChroniclesContainer } from "@/features/tracker";

export const metadata: Metadata = {
  title: "Chronicles | SenkaiHub",
  description: "Track your anime and manga in your Journal, consult Oracle, and browse the Akashic Records.",
};

export default function ChroniclesPage() {
  return (
    <div className="flex min-h-screen bg-background pb-[calc(4.5rem+env(safe-area-inset-bottom,0px))] text-foreground md:pb-0">
      <SidebarNav accountAction={<AccountActionContainer />} />

      <div className="flex min-w-0 flex-1 flex-col">
        <TopHeader />

        <main className="mx-auto w-full max-w-[1400px] flex-1 px-4 py-5 sm:px-6 sm:py-6 lg:px-8 xl:px-10">
          <Suspense
            fallback={
              <div className="mx-auto flex w-full max-w-6xl flex-col gap-5">
                <div className="h-12 w-64 animate-pulse rounded-[10px] bg-secondary/50" />
                <div className="h-8 w-80 animate-pulse rounded-[8px] bg-secondary/40" />
                <div className="grid grid-cols-1 gap-4 lg:grid-cols-2">
                  <div className="h-28 animate-pulse rounded-[12px] bg-secondary/40" />
                  <div className="h-28 animate-pulse rounded-[12px] bg-secondary/40" />
                </div>
              </div>
            }
          >
            <ChroniclesContainer />
          </Suspense>
        </main>
      </div>

      <MobileBottomNav />
    </div>
  );
}
