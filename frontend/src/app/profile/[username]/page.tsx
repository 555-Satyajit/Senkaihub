import type { Metadata } from "next";
import { SidebarNav } from "@/components/layout/sidebar-nav";
import { AccountActionContainer } from "@/features/auth";
import { MobileBottomNav } from "@/components/layout/mobile-bottom-nav";
import { ProfileContainer, ProfileTopNavbarContainer } from "@/features/profile";

interface UserProfilePageProps {
  params: Promise<{ username: string }>;
}

export async function generateMetadata({ params }: UserProfilePageProps): Promise<Metadata> {
  const { username } = await params;
  return { title: `@${username} — SenkaiHub` };
}

export default async function UserProfilePage({ params }: UserProfilePageProps) {
  const { username } = await params;

  return (
    <div className="flex min-h-screen bg-background text-foreground pb-[calc(4.5rem+env(safe-area-inset-bottom,0px))] md:pb-0">
      <SidebarNav accountAction={<AccountActionContainer />} />

      {/* Full width with the profile navbar (no right sidebar) */}
      <div className="flex-1 flex flex-col min-w-0">
        <ProfileTopNavbarContainer username={username} />
        <main className="flex-1 px-3 py-4 sm:px-6 sm:py-6 lg:px-8 xl:px-10 w-full">
          <ProfileContainer username={username} />
        </main>
      </div>

      <MobileBottomNav />
    </div>
  );
}
