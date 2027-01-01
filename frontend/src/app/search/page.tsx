import { Suspense } from "react";
import type { Metadata } from "next";
import { SidebarNav } from "@/components/layout/sidebar-nav";
import { TopHeader } from "@/components/layout/top-header";
import { MobileBottomNav } from "@/components/layout/mobile-bottom-nav";
import { AccountActionContainer } from "@/features/auth";
import { SearchPageContainer } from "@/features/search";

export const metadata: Metadata = {
  title: "Search | SenkaiHub",
  description: "Explore artwork and search clans, anime, manga, posts, and creators on SenkaiHub.",
};

export default function SearchPage() {
  return (
    <div className="flex min-h-screen bg-background pb-[calc(4.5rem+env(safe-area-inset-bottom,0px))] text-foreground md:pb-0">
      <SidebarNav accountAction={<AccountActionContainer />} />

      <div className="flex min-w-0 flex-1 flex-col">
        <div className="hidden md:block">
          <TopHeader />
        </div>

        <main className="mx-auto w-full max-w-[1720px] flex-1 px-3 py-2 sm:px-6 sm:py-6 lg:px-8 xl:px-10">
          <Suspense fallback={<div className="py-12 text-center text-sm text-muted-foreground">Loading search…</div>}>
            <SearchPageContainer />
          </Suspense>
        </main>
      </div>

      <MobileBottomNav />
    </div>
  );
}
