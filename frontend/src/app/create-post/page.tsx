import { SidebarNav } from "@/components/layout/sidebar-nav";
import { AccountActionContainer } from "@/features/auth";
import { TopHeader } from "@/components/layout/top-header";
import { MobileBottomNav } from "@/components/layout/mobile-bottom-nav";
import { CreatePostContainer } from "@/features/create-post/containers/CreatePostContainer";

interface CreatePostPageProps {
  searchParams: Promise<{ clan?: string | string[]; vault?: string | string[] }>;
}

export default async function CreatePostPage({ searchParams }: CreatePostPageProps) {
  const { clan, vault } = await searchParams;
  return (
    <div className="flex min-h-screen bg-background text-foreground pb-[calc(4.5rem+env(safe-area-inset-bottom,0px))] md:pb-0">
      {/* 1. Desktop Left Navigation Bar */}
      <SidebarNav accountAction={<AccountActionContainer />} />

      {/* 2. Main Content Area matching /feed, /clans, and /profile */}
      <div className="flex-1 flex flex-col min-w-0">
        {/* Top Header Navigation (hidden on mobile so the Create post bar sits flush at top) */}
        <div className="hidden md:block">
          <TopHeader />
        </div>

        {/* Content Canvas */}
        <main className="flex-1 px-4 py-2 sm:px-6 sm:py-6 lg:px-8 xl:px-10 max-w-[1400px] w-full mx-auto">
          <CreatePostContainer
            requestedClan={typeof clan === "string" ? clan : null}
            requestedVault={typeof vault === "string" ? vault : null}
          />
        </main>
      </div>

      {/* 3. Mobile Navigation Bar */}
      <MobileBottomNav />
    </div>
  );
}
