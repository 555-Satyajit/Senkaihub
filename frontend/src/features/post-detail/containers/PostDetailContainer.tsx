"use client";

import { useState } from "react";
import Image from "next/image";
import Link from "next/link";
import { useRouter } from "next/navigation";
import { 
  ArrowLeft, 
  Send, 
  Share2, 
  Bookmark, 
  Eye, 
  ShieldAlert,
  BarChart2
} from "lucide-react";
import { PostItem } from "@/features/feed/model/feed-types";
import { usePostActions } from "@/features/feed/hooks/usePostActions";
import { usePostView } from "@/features/feed/hooks/usePostView";
import { pollOptionViews } from "@/features/feed/model/poll";
import { useDoubleTap } from "@/hooks/use-double-tap";
import { Button } from "@/components/ui/button";
import { Badge } from "@/components/ui/badge";
import { Dialog, DialogContent, DialogTitle } from "@/components/ui/dialog";
import { FeedRightSidebar } from "@/features/feed/components/FeedRightSidebar";
import { CommentThreadContainer } from "@/features/comments";
import { ApexChampionBadge, ApexGalleryBadge, useRecordGalleryShard } from "@/features/hall-of-fame";
import { PostMoreMenuContainer } from "./PostMoreMenuContainer";
import { SoulShardIcon } from "@/components/icons/soul-shard-icon";

interface PostDetailContainerProps {
  post: PostItem;
}

const sparks = [
  { id: 1, tx: "-14px", ty: "-22px", size: "w-1.5 h-1.5" },
  { id: 2, tx: "14px", ty: "-20px", size: "w-2 h-2" },
  { id: 3, tx: "-20px", ty: "-4px", size: "w-1 h-1" },
  { id: 4, tx: "20px", ty: "-2px", size: "w-1.5 h-1.5" },
  { id: 5, tx: "0px", ty: "-26px", size: "w-2 h-2" },
];

export function PostDetailContainer({ post }: PostDetailContainerProps) {
  const router = useRouter();
  const recordGalleryShard = useRecordGalleryShard();
  const viewRef = usePostView(post.id);
  const {
    sharded,
    shardsCount,
    isAnimating,
    isBookmarked,
    poll,
    selectedPollOption,
    isVoting,
    voteError,
    toggleShard,
    toggleBookmark,
    votePoll,
  } = usePostActions(post, { onSharded: recordGalleryShard });
  const [isImagePreviewOpen, setIsImagePreviewOpen] = useState(false);
  // One handler for mouse and touch: tap opens the preview, double-tap shards (never both).
  const handleImageTap = useDoubleTap(
    () => setIsImagePreviewOpen(true),
    () => void toggleShard(),
  );
  const pollViews = poll ? pollOptionViews(poll, selectedPollOption) : [];
  const hasVoted = selectedPollOption !== null;

  const sharePost = async () => {
    const url =
      typeof window !== "undefined" ? `${window.location.origin}/post/${post.id}` : `/post/${post.id}`;
    if (typeof navigator !== "undefined" && navigator.share) {
      try {
        await navigator.share({ title: post.title || post.caption || "SenkaiHub Post", url });
        return;
      } catch {
        // User cancelled or share failed; fall back to copy
      }
    }
    if (typeof navigator !== "undefined" && navigator.clipboard) {
      await navigator.clipboard.writeText(url).catch(() => {});
    }
  };

  return (
    <div className="flex flex-col gap-4">
      {/* Top Bar Navigation */}
      <div className="flex items-center justify-between pb-1">
        <Button
          variant="ghost"
          size="sm"
          onClick={() => router.back()}
          className="gap-2 text-muted-foreground hover:text-foreground -ml-2 rounded-xl"
        >
          <ArrowLeft className="w-4 h-4" />
          <span className="text-xs font-semibold">Back to Feed</span>
        </Button>

        <div className="flex items-center gap-2">
          <Button
            variant="ghost"
            size="icon"
            aria-label="Share post"
            onClick={sharePost}
            className="w-8 h-8 rounded-lg text-muted-foreground hover:text-foreground"
          >
            <Share2 className="w-4 h-4" />
          </Button>
          <Button
            variant="ghost"
            size="icon"
            aria-label={isBookmarked ? "Remove bookmark" : "Bookmark post"}
            aria-pressed={isBookmarked}
            onClick={() => void toggleBookmark()}
            className={`w-8 h-8 rounded-lg ${
              isBookmarked ? "text-primary hover:text-primary/90" : "text-muted-foreground hover:text-foreground"
            }`}
          >
            <Bookmark className={`w-4 h-4 ${isBookmarked ? "fill-primary" : ""}`} />
          </Button>
          <PostMoreMenuContainer postId={post.id} authorUsername={post.author.username} />
        </div>
      </div>

      {/* Main Grid: Responsive 2-column layout matching the Feed */}
      <div className="grid grid-cols-1 lg:grid-cols-12 xl:grid-cols-14 gap-6 xl:gap-8 items-start">
        {/* Left / Center Column: Post Content + Comments Stream seamlessly together (NO BOX IN BOX) */}
        <div className="lg:col-span-7 xl:col-span-9 flex flex-col gap-6">
          {/* Post Content */}
          <div ref={viewRef} className="flex flex-col gap-3.5 md:gap-4">
            {/* 1. Author & Clan Header */}
            <div className="flex items-center justify-between">
              <div className="flex items-center gap-2.5 md:gap-3 min-w-0">
                <Link href={`/profile/${post.author.username}`} className="relative shrink-0 group/avatar">
                  <div className="p-[2px] rounded-full bg-gradient-to-tr from-primary via-accent to-primary group-hover/avatar:brightness-110 transition-all flex items-center justify-center">
                    <div className="w-10 h-10 md:w-11 md:h-11 rounded-full overflow-hidden relative bg-secondary">
                      <Image
                        src={post.author.avatar}
                        alt={post.author.name}
                        fill
                        className="object-cover rounded-full"
                      />
                    </div>
                  </div>
                </Link>

                <div className="min-w-0">
                  <div className="flex items-center gap-1.5 md:gap-2 flex-wrap">
                    <Link 
                      href={`/profile/${post.author.username}`}
                      className="font-heading font-bold text-xs md:text-sm text-foreground hover:underline cursor-pointer truncate"
                    >
                      {post.author.username}
                    </Link>
                    {post.isApexGallery && <ApexGalleryBadge />}
                    {post.apexChampion && (
                      <ApexChampionBadge champion={post.apexChampion} size="sm" />
                    )}
                    <Badge 
                      variant="outline"
                      className="text-[9px] md:text-[10px] font-semibold px-1.5 py-0 md:px-2 md:py-0.5 rounded-md border-border/80 bg-secondary/80 text-foreground shrink-0"
                    >
                      {post.author.clan}
                    </Badge>
                  </div>
                  <div className="flex items-center gap-1.5 text-[11px] md:text-xs text-muted-foreground mt-0.5 truncate">
                    <span className="truncate">{post.animeTitle}</span>
                    <span>•</span>
                    <span className="shrink-0">{post.timeAgo}</span>
                  </div>
                </div>
              </div>

              <div className="flex items-center gap-2 shrink-0">
                <Badge 
                  variant="secondary"
                  className="text-[10px] sm:text-xs font-semibold px-2 sm:px-2.5 py-0.5 rounded-lg border border-border"
                >
                  {post.category}
                </Badge>
              </div>
            </div>

            {/* 2. Media with Double-Click / Double-Tap Shard Ignition */}
            {post.imageUrl?.trim() && (
            <button
              type="button"
              onClick={handleImageTap}
              aria-label="Open image preview (double-tap to Soul Shard)"
              className="relative block w-full aspect-square sm:aspect-[4/3] md:h-[460px] xl:h-[520px] rounded-2xl overflow-hidden bg-secondary select-none cursor-pointer group touch-manipulation focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-primary"
            >
              <Image
                src={post.imageUrl}
                alt={post.title || post.caption || "Post media"}
                fill
                priority
                unoptimized
                className="object-cover group-hover:scale-[1.01] transition-transform duration-300"
              />

              {/* Double-tap large centered flame animation */}
              {isAnimating && (
                <span className="absolute inset-0 flex items-center justify-center pointer-events-none z-20" aria-hidden="true">
                  <span className="animate-shard-pop drop-shadow-xl drop-shadow-primary/80">
                    <SoulShardIcon filled className="w-24 h-24 text-primary" />
                  </span>
                </span>
              )}

              {post.spoilerSafeFor && (
                <Badge
                  variant="outline"
                  className="absolute top-4 left-4 bg-background/80 backdrop-blur-md px-2.5 py-1 rounded-lg flex items-center gap-1.5 border-accent/40 shadow-lg text-[11px] font-bold text-accent pointer-events-none"
                >
                  <ShieldAlert aria-hidden="true" focusable="false" className="w-3.5 h-3.5 text-accent" />
                  <span>Safe for {post.spoilerSafeFor}</span>
                </Badge>
              )}
            </button>
            )}

            {/* Title, Caption, Poll & Hashtags */}
            <div className="flex flex-col gap-2">
              {post.title && (
                <h1 className="font-heading font-bold text-lg md:text-xl text-foreground leading-snug">
                  {post.title}
                </h1>
              )}

              {post.caption && (
                <p className="text-xs md:text-sm leading-relaxed text-foreground/85">
                  {post.caption}
                </p>
              )}

              {poll && pollViews.length > 0 && (
                <div className="flex flex-col gap-2.5 my-1.5 p-3.5 rounded-xl bg-secondary/30 border border-border/60">
                  <div className="flex items-center justify-between text-xs font-semibold text-foreground">
                    <span className="inline-flex items-center gap-1.5 text-primary">
                      <BarChart2 className="w-3.5 h-3.5" />
                      Poll
                    </span>
                    <span className="text-[11px] font-normal text-muted-foreground">
                      {poll.duration} left
                    </span>
                  </div>
                  {pollViews.map((opt) => (
                    <button
                      key={opt.id}
                      type="button"
                      disabled={hasVoted || isVoting}
                      aria-pressed={opt.isSelected}
                      onClick={() => void votePoll(opt.id)}
                      className={`relative overflow-hidden w-full min-h-[40px] px-3.5 py-2 rounded-lg border text-left text-xs md:text-sm font-medium transition-colors cursor-pointer disabled:cursor-default flex items-center justify-between gap-2 ${
                        opt.isSelected
                          ? "border-primary/60 text-foreground"
                          : "border-border/50 text-foreground/90 hover:bg-secondary/50"
                      }`}
                    >
                      {hasVoted && (
                        <span
                          className={`absolute inset-y-0 left-0 transition-all duration-300 ${
                            opt.isSelected ? "bg-primary/20" : "bg-secondary/50"
                          }`}
                          style={{ width: `${opt.percent}%` }}
                          aria-hidden="true"
                        />
                      )}
                      <span className="relative z-10 truncate">{opt.text}</span>
                      {hasVoted && (
                        <span className="relative z-10 text-xs font-semibold tabular-nums text-muted-foreground shrink-0">
                          {opt.percent}%
                        </span>
                      )}
                    </button>
                  ))}
                  {voteError && (
                    <p role="alert" className="text-[11px] text-destructive px-0.5">
                      {voteError}
                    </p>
                  )}
                  <div className="flex items-center justify-between text-[11px] text-muted-foreground pt-0.5 px-0.5">
                    <span>{isVoting ? "Recording vote…" : `${poll.totalVotes.toLocaleString()} votes`}</span>
                  </div>
                </div>
              )}

              {post.hashtags.length > 0 && (
                <div className="flex flex-wrap gap-1.5">
                  {post.hashtags.map((tag) => (
                    <span key={tag} className="text-primary font-medium hover:underline cursor-pointer text-xs">
                      {tag}
                    </span>
                  ))}
                </div>
              )}
            </div>

            {/* 3. Action Bar: Feed-identical Soul Shard Button */}
            <div className="flex items-center justify-between pt-1 gap-2">
              <div className="flex items-center gap-2 min-w-0">
                {/* Soul Shard Pill matching feed */}
                <div className="relative flex items-center gap-2">
                  <Button
                    variant="ghost"
                    size="sm"
                    onClick={toggleShard}
                    aria-label={sharded ? "Remove Soul Shard" : "Ignite Soul Shard"}
                    aria-pressed={sharded}
                    className={`relative h-8 px-2 gap-1.5 rounded-xl transition-all group overflow-visible hover:bg-secondary/40 ${
                      sharded 
                        ? "text-primary" 
                        : "text-muted-foreground hover:text-primary"
                    }`}
                  >
                    <div className={isAnimating ? "animate-shard-pop" : "group-hover:scale-115 transition-transform"}>
                      <SoulShardIcon 
                        filled={sharded} 
                        className={`w-4 h-4 ${
                          sharded ? "text-primary filter drop-shadow-md drop-shadow-primary/50" : "text-muted-foreground group-hover:text-primary"
                        }`} 
                      />
                    </div>

                    <span className={`text-xs font-semibold ${sharded ? "text-primary font-bold" : "text-foreground"}`}>
                      {shardsCount.toLocaleString()} Shards
                    </span>

                    {isAnimating && (
                      <div className="absolute inset-0 flex items-center justify-center pointer-events-none" aria-hidden="true">
                        {sparks.map((s) => (
                          <span
                            key={s.id}
                            className={`absolute rounded-full bg-primary animate-spark shadow-[0_0_6px_var(--primary)] ${s.size}`}
                            style={
                              {
                                "--tx": s.tx,
                                "--ty": s.ty,
                              } as React.CSSProperties
                            }
                          />
                        ))}
                      </div>
                    )}
                  </Button>

                  <Button
                    variant="ghost"
                    size="sm"
                    onClick={sharePost}
                    className="h-9 px-3 rounded-xl flex items-center gap-1.5 text-xs font-semibold text-foreground hover:bg-secondary/60 transition-colors cursor-pointer"
                  >
                    <Send className="w-4 h-4" />
                    <span>Share</span>
                  </Button>
                </div>
              </div>

              {/* Views count */}
              <div className="flex items-center gap-1.5 text-xs text-muted-foreground font-medium">
                <Eye aria-hidden="true" focusable="false" className="w-4 h-4 text-accent stroke-[2]" />
                <span className="font-semibold text-foreground/80">{post.viewsCount} views</span>
              </div>
            </div>
          </div>

          {/* Divider */}
          <div className="h-[1px] bg-border/40 w-full" />

          {/* Comment Thread (Directly part of the page stream, no card wrapper) */}
          <CommentThreadContainer 
            postId={post.id} 
            postOwnerUsername={post.author.username}
          />
        </div>

        {/* Right Sidebar: Clan Profile, Suggested, Clan Wars */}
        <aside className="hidden lg:block lg:col-span-5 xl:col-span-5 sticky top-20">
          <FeedRightSidebar />
        </aside>
      </div>

      {post.imageUrl?.trim() && (
        <Dialog open={isImagePreviewOpen} onOpenChange={setIsImagePreviewOpen}>
          <DialogContent className="max-w-4xl w-[95vw] p-2 sm:p-4 bg-background/95 border-border/60 rounded-2xl">
            <DialogTitle className="sr-only">
              {post.title || post.caption || "Full image preview"}
            </DialogTitle>
            <div className="relative w-full h-[75vh] max-h-[800px]">
              <Image
                src={post.imageUrl}
                alt={post.title || post.caption || "Full image preview"}
                fill
                className="object-contain"
                unoptimized
              />
            </div>
          </DialogContent>
        </Dialog>
      )}
    </div>
  );
}
