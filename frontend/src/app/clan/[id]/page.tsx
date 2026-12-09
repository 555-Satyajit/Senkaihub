import { Metadata } from "next";
import { notFound } from "next/navigation";
import { SidebarNav } from "@/components/layout/sidebar-nav";
import { AccountActionContainer } from "@/features/auth";
import { TopHeader } from "@/components/layout/top-header";
import { MobileBottomNav } from "@/components/layout/mobile-bottom-nav";
import { getSampleClanDetail } from "@/features/clans/model/sample-clan-details";
import { ClanDetailContainer } from "@/features/clans/containers/ClanDetailContainer";

interface ClanPageProps {
  params: Promise<{
    id: string;
  }>;
}

export async function generateMetadata({ params }: ClanPageProps): Promise<Metadata> {
  const { id } = await params;
  const clan = getSampleClanDetail(id);
  if (!clan) return { title: "Clan not found | SenkaiHub" };

  return {
    title: `${clan.name} — Clan Citadel | SenkaiHub`,
    description: clan.motto,
  };
}

export default async function ClanPage({ params }: ClanPageProps) {
  const { id } = await params;
  // Unknown ids 404 instead of silently showing another clan.
  const clan = getSampleClanDetail(id);

  if (!clan) {
    notFound();
  }

  return (
    <div className="flex min-h-screen bg-background text-foreground">
      {/* 1. Left Vertical Nav Bar */}
      <SidebarNav accountAction={<AccountActionContainer />} />

      {/* Main Content Area */}
      <div className="flex-1 flex flex-col min-w-0">
        {/* 2. Top Header Navigation (Desktop only) */}
        <div className="hidden md:block">
          <TopHeader />
        </div>

        {/* 3. Clan Citadel Canvas */}
        <main className="flex-1 px-3 py-4 sm:px-6 sm:py-6 lg:px-8 xl:px-10 max-w-[1720px] w-full mx-auto">
          <ClanDetailContainer clan={clan} />
        </main>
      </div>

      {/* 4. Bottom Navigation Bar for Mobile */}
      <MobileBottomNav />
    </div>
  );
}
