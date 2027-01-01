import { Metadata } from "next";
import { notFound } from "next/navigation";
import { SidebarNav } from "@/components/layout/sidebar-nav";
import { AccountActionContainer } from "@/features/auth";
import { TopHeader } from "@/components/layout/top-header";
import { MobileBottomNav } from "@/components/layout/mobile-bottom-nav";
import { fetchPostForPage } from "@/features/post-detail/api/post-page-api";
import { LockedPost } from "@/features/post-detail/components/LockedPost";
import { PostDetailContainer } from "@/features/post-detail/containers/PostDetailContainer";
import { LOCKED_POST_METADATA } from "@/features/post-detail/model/locked-post";

interface PostPageProps {
  params: Promise<{
    id: string;
  }>;
}

export async function generateMetadata({ params }: PostPageProps): Promise<Metadata> {
  const { id } = await params;
  const result = await fetchPostForPage(id);
  if (result.status === "locked") return LOCKED_POST_METADATA;
  if (result.status === "missing") return { title: "Post not found | SenkaiHub" };

  const { post } = result;
  return {
    title: `${post.author.username} on SenkaiHub: "${post.animeTitle}"`,
    description: post.caption,
  };
}

export default async function PostPage({ params }: PostPageProps) {
  const { id } = await params;
  const result = await fetchPostForPage(id);
  if (result.status === "missing") notFound();

  return (
    <div className="flex min-h-screen bg-background text-foreground pb-[calc(4.5rem+env(safe-area-inset-bottom,0px))] md:pb-0">
      {/* 1. Desktop Nav */}
      <SidebarNav accountAction={<AccountActionContainer />} />

      <div className="flex-1 flex flex-col min-w-0">
        {/* 2. Top Header */}
        <TopHeader />

        {/* 3. Post Detail + Comment Thread Container */}
        <main className="flex-1 px-3 py-4 sm:px-6 sm:py-6 lg:px-8 xl:px-10 max-w-[1720px] w-full mx-auto">
          {result.status === "locked" ? (
            <LockedPost lock={result.lock} />
          ) : (
            <PostDetailContainer post={result.post} />
          )}
        </main>
      </div>

      {/* 4. Mobile Bottom Nav */}
      <MobileBottomNav />
    </div>
  );
}
