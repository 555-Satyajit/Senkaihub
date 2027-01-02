import type { Metadata } from "next";
import { notFound } from "next/navigation";
import { MobileBottomNav } from "@/components/layout/mobile-bottom-nav";
import { SidebarNav } from "@/components/layout/sidebar-nav";
import { TopHeader } from "@/components/layout/top-header";
import { AccountActionContainer } from "@/features/auth";
import { SeriesDetailContainer } from "@/features/tracker";

export const metadata: Metadata = {
  title: "Chronicles | SenkaiHub",
  description: "Anime, manga, manhwa, and manhua details in SenkaiHub Chronicles.",
};

interface SeriesPageProps {
  params: Promise<{ id: string }>;
}

export default async function ChronicleSeriesPage({ params }: SeriesPageProps) {
  const { id } = await params;
  const seriesId = /^\d+$/.test(id) ? Number(id) : NaN;
  if (!Number.isSafeInteger(seriesId) || seriesId < 1) {
    notFound();
  }

  return (
    <div className="flex min-h-screen bg-background pb-[calc(4.5rem+env(safe-area-inset-bottom,0px))] text-foreground md:pb-0">
      <SidebarNav accountAction={<AccountActionContainer />} />

      <div className="flex min-w-0 flex-1 flex-col">
        <TopHeader />

        <main className="mx-auto w-full max-w-[1400px] flex-1 px-4 py-5 sm:px-6 sm:py-6 lg:px-8 xl:px-10">
          <SeriesDetailContainer seriesId={seriesId} />
        </main>
      </div>

      <MobileBottomNav />
    </div>
  );
}
