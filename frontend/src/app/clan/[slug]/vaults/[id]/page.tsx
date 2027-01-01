import type { Metadata } from "next";
import { notFound } from "next/navigation";
import { SidebarNav } from "@/components/layout/sidebar-nav";
import { AccountActionContainer } from "@/features/auth";
import { TopHeader } from "@/components/layout/top-header";
import { MobileBottomNav } from "@/components/layout/mobile-bottom-nav";
import { ClanMessage, VaultPageContainer } from "@/features/clans";
import { fetchClanForPage } from "@/features/clans/api/clan-page-api";
import { FeatureGate } from "@/features/flags/components/FeatureGate";

interface VaultPageProps {
  params: Promise<{ slug: string; id: string }>;
}

/** The same for everybody: which series a clan has a vault for is for its members only. */
export const metadata: Metadata = {
  title: "Spoiler vault | SenkaiHub",
  robots: { index: false },
};

export default async function VaultPage({ params }: VaultPageProps) {
  const { slug, id } = await params;
  if (!/^[1-9]\d{0,14}$/.test(id)) notFound();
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
            <FeatureGate
              flag="clans.vaults"
              fallback={<ClanMessage title="Spoiler vaults aren't available" />}
            >
              <VaultPageContainer
                key={`${slug}/${id}`}
                slug={slug}
                vaultId={Number(id)}
                initialClan={result.status === "found" ? result.clan : undefined}
              />
            </FeatureGate>
          </FeatureGate>
        </main>
      </div>

      <MobileBottomNav />
    </div>
  );
}
