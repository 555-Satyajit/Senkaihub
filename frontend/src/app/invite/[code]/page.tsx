import type { Metadata } from "next";
import { SidebarNav } from "@/components/layout/sidebar-nav";
import { AccountActionContainer } from "@/features/auth";
import { TopHeader } from "@/components/layout/top-header";
import { MobileBottomNav } from "@/components/layout/mobile-bottom-nav";
import { ClanMessage, InviteContainer } from "@/features/clans";
import { FeatureGate } from "@/features/flags/components/FeatureGate";

export const metadata: Metadata = {
  title: "Clan invite | SenkaiHub",
  // The address is the invite: keep it out of search results and other sites' logs.
  robots: { index: false },
  referrer: "same-origin",
};

interface InvitePageProps {
  params: Promise<{ code: string }>;
}

export default async function InvitePage({ params }: InvitePageProps) {
  const { code } = await params;
  return (
    <div className="flex min-h-screen bg-background text-foreground pb-[calc(4.5rem+env(safe-area-inset-bottom,0px))] md:pb-0">
      <SidebarNav accountAction={<AccountActionContainer />} />
      <div className="flex min-w-0 flex-1 flex-col">
        <TopHeader />
        <main className="mx-auto w-full max-w-xl flex-1 px-3 py-6 sm:px-6 sm:py-10">
          <FeatureGate
            flag="clans"
            fallback={<ClanMessage title="Clans are switched off" text="Check back later." />}
          >
            <InviteContainer key={code} code={decodeURIComponent(code)} />
          </FeatureGate>
        </main>
      </div>
      <MobileBottomNav />
    </div>
  );
}
