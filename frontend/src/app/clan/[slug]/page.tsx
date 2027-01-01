import type { Metadata } from "next";
import { notFound } from "next/navigation";
import { SidebarNav } from "@/components/layout/sidebar-nav";
import { AccountActionContainer } from "@/features/auth";
import { TopHeader } from "@/components/layout/top-header";
import { MobileBottomNav } from "@/components/layout/mobile-bottom-nav";
import { ClanMessage, ClanPageContainer } from "@/features/clans";
import { fetchClanForPage } from "@/features/clans/api/clan-page-api";
import { FeatureGate } from "@/features/flags/components/FeatureGate";
import { WarFrontContainer } from "@/features/wars";

interface ClanPageProps {
  params: Promise<{ slug: string }>;
}

export async function generateMetadata({ params }: ClanPageProps): Promise<Metadata> {
  const { slug } = await params;
  const result = await fetchClanForPage(slug);
  if (result.status === "missing") return { title: "Clan not found | SenkaiHub" };
  if (result.status === "unavailable") return { title: "Clan | SenkaiHub" };
  const { name, tag, motto, description } = result.clan;
  return {
    title: `${name} [${tag}] | SenkaiHub`,
    description: motto || description || `${name} is a clan on SenkaiHub.`,
  };
}

export default async function ClanPage({ params }: ClanPageProps) {
  const { slug } = await params;
  const result = await fetchClanForPage(slug);
  if (result.status === "missing") notFound();

  return (
    <div className="flex min-h-screen bg-background text-foreground pb-[calc(4.5rem+env(safe-area-inset-bottom,0px))] md:pb-0">
      <SidebarNav accountAction={<AccountActionContainer />} />

      <div className="flex min-w-0 flex-1 flex-col">
        <div className="hidden md:block">
          <TopHeader />
        </div>

        <main className="mx-auto w-full max-w-[1720px] flex-1 px-3 py-4 sm:px-6 sm:py-6 lg:px-8 xl:px-10">
          <FeatureGate
            flag="clans"
            fallback={<ClanMessage title="Clans are switched off" text="Check back later." />}
          >
            {/* The key starts over when one clan's page leads straight to another's. */}
            <ClanPageContainer
              key={slug}
              slug={slug}
              initialClan={result.status === "found" ? result.clan : undefined}
              wars={<WarFrontContainer slug={slug} />}
            />
          </FeatureGate>
        </main>
      </div>

      {/* Hides itself here: a clan's page has its own bottom bar. */}
      <MobileBottomNav />
    </div>
  );
}
