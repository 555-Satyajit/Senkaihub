import { Suspense } from "react";
import type { Metadata } from "next";
import { SidebarNav } from "@/components/layout/sidebar-nav";
import { AccountActionContainer } from "@/features/auth";
import { MobileBottomNav } from "@/components/layout/mobile-bottom-nav";
import { ProfileContainer, ProfilePageSkeleton, ProfileTopNavbarContainer } from "@/features/profile";

export const metadata: Metadata = {
  title: "Your profile — SenkaiHub",
};

export default function ProfilePage() {
  return (
    <div className="flex min-h-screen bg-background text-foreground pb-[calc(4.5rem+env(safe-area-inset-bottom,0px))] md:pb-0">
      <SidebarNav accountAction={<AccountActionContainer />} />

      {/* Full width with the profile navbar (no right sidebar) */}
      <div className="flex-1 flex flex-col min-w-0">
        <ProfileTopNavbarContainer />
        <main className="flex-1 px-3 py-4 sm:px-6 sm:py-6 lg:px-8 xl:px-10 w-full">
          {/* The address says whether to open the edit dialog, and only the browser knows it. */}
          <Suspense fallback={<ProfilePageSkeleton />}>
            <ProfileContainer />
          </Suspense>
        </main>
      </div>

      <MobileBottomNav />
    </div>
  );
}
