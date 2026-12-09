import { Metadata } from "next";
import { cookies } from "next/headers";
import { notFound } from "next/navigation";
import { SidebarNav } from "@/components/layout/sidebar-nav";
import { AccountActionContainer } from "@/features/auth";
import { TopHeader } from "@/components/layout/top-header";
import { MobileBottomNav } from "@/components/layout/mobile-bottom-nav";
import { ApiFeedPost, mapApiPostToPostItem } from "@/features/feed/api/feed-api";
import { PostItem } from "@/features/feed/model/feed-types";
import { PostDetailContainer } from "@/features/post-detail/containers/PostDetailContainer";

const API_BASE = process.env.NEXT_PUBLIC_API_URL || "http://localhost:8000";

interface PostPageProps {
  params: Promise<{
    id: string;
  }>;
}

async function fetchPostById(id: string): Promise<PostItem | null> {
  const cookieStore = await cookies();
  const cookieHeader = cookieStore
    .getAll()
    .map((c) => `${c.name}=${c.value}`)
    .join("; ");

  const res = await fetch(`${API_BASE}/api/posts/${id}`, {
    headers: cookieHeader ? { Cookie: cookieHeader } : undefined,
    cache: "no-store",
  });

  if (!res.ok) return null;
  const data: ApiFeedPost = await res.json();
  return mapApiPostToPostItem(data);
}

export async function generateMetadata({ params }: PostPageProps): Promise<Metadata> {
  const { id } = await params;
  const post = await fetchPostById(id);

  if (!post) {
    return { title: "Post not found | SenkaiHub" };
  }

  return {
    title: `${post.author.username} on SenkaiHub: "${post.animeTitle}"`,
    description: post.caption,
  };
}

export default async function PostPage({ params }: PostPageProps) {
  const { id } = await params;
  const post = await fetchPostById(id);

  if (!post) {
    notFound();
  }

  return (
    <div className="flex min-h-screen bg-background text-foreground pb-[calc(4.5rem+env(safe-area-inset-bottom,0px))] md:pb-0">
      {/* 1. Desktop Nav */}
      <SidebarNav accountAction={<AccountActionContainer />} />

      <div className="flex-1 flex flex-col min-w-0">
        {/* 2. Top Header */}
        <TopHeader />

        {/* 3. Post Detail + Comment Thread Container */}
        <main className="flex-1 px-3 py-4 sm:px-6 sm:py-6 lg:px-8 xl:px-10 max-w-[1720px] w-full mx-auto">
          <PostDetailContainer post={post} />
        </main>
      </div>

      {/* 4. Mobile Bottom Nav */}
      <MobileBottomNav />
    </div>
  );
}
