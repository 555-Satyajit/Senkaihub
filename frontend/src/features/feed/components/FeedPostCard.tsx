"use client";

import { useRef, useState, type ReactNode } from "react";
import Image from "next/image";
import Link from "next/link";
import {
  BadgeCheck,
  MessageCircle,
  Send,
  Bookmark,
  MoreHorizontal,
  Pencil,
  Trash2,
  Eye,
  ShieldAlert,
  Copy,
  UserCheck,
  UserPlus,
  Flag,
  VolumeX,
  BarChart2
} from "lucide-react";
import { Button } from "@/components/ui/button";
import { Input } from "@/components/ui/input";
import { Textarea } from "@/components/ui/textarea";
import { Label } from "@/components/ui/label";
import { Card } from "@/components/ui/card";
import { Dialog, DialogContent, DialogTitle } from "@/components/ui/dialog";
import { Badge } from "@/components/ui/badge";
import {
  DropdownMenu,
  DropdownMenuContent,
  DropdownMenuItem,
  DropdownMenuSeparator,
  DropdownMenuTrigger,
} from "@/components/ui/dropdown-menu";
import { SoulShardIcon } from "@/components/icons/soul-shard-icon";
import { useDoubleTap } from "@/hooks/use-double-tap";
import { PostItem } from "../model/feed-types";
import { pollOptionViews } from "../model/poll";
import { usePostView } from "../hooks/usePostView";
import { usePostActions } from "../hooks/usePostActions";
import { useCurrentUser } from "@/features/auth";
import { useRecordApexShard } from "@/features/hall-of-fame";
import { ReportPostDialogContainer, canReportPost } from "@/features/report";
import { VerifyOcDialogContainer, canVerifyPost } from "@/features/verified-oc";
import { PostBadges } from "./PostBadges";
import { PostClanLabel } from "./PostClanLabel";

interface FeedPostCardProps {
  post: PostItem;
  /** Only the first card in a list should preload its image. */
  priority?: boolean;
  /** Static preview (sample data): no API calls, no view tracking, actions disabled. */
  readOnly?: boolean;
  /** "flat" renders a borderless hairline-divided row with title above media. */
  variant?: "card" | "flat";
  /** Hide the clan link inside a clan's own feed while keeping lock/sealed indicators. */
  hideClanLabel?: boolean;
  /** More items for the post's menu, for the screen it is shown on. */
  menuItems?: ReactNode;
  onPostUpdated?: (post: PostItem) => void;
  onPostRemoved?: (postId: string) => void;
  onPostBookmarked?: (postId: string, isBookmarked: boolean) => void;
}

const sparks = [
  { id: 1, tx: "-14px", ty: "-22px", size: "w-1.5 h-1.5" },
  { id: 2, tx: "14px", ty: "-20px", size: "w-2 h-2" },
  { id: 3, tx: "-20px", ty: "-4px", size: "w-1 h-1" },
  { id: 4, tx: "20px", ty: "-2px", size: "w-1.5 h-1.5" },
  { id: 5, tx: "0px", ty: "-26px", size: "w-2 h-2" },
];

function errorText(err: unknown, fallback: string): string {
  return err instanceof Error && err.message ? err.message : fallback;
}

export function FeedPostCard({
  post,
  priority = false,
  readOnly = false,
  variant = "card",
  hideClanLabel = false,
  menuItems,
  onPostUpdated,
  onPostRemoved,
  onPostBookmarked,
}: FeedPostCardProps) {
  const viewRef = usePostView(readOnly ? null : post.id);
  const { user } = useCurrentUser();
  const recordApexShard = useRecordApexShard();
  const {
    sharded,
    shardsCount,
    isBookmarked,
    poll,
    selectedPollOption,
    isVoting,
    voteError,
    title: postTitle,
    caption: postCaption,
    isDeleted,
    isAnimating,
    toggleShard: toggleShardAction,
    toggleBookmark: toggleBookmarkAction,
    votePoll,
    editPost,
    removePost,
  } = usePostActions(post, {
    onUpdated: onPostUpdated,
    onRemoved: onPostRemoved,
    onBookmarked: onPostBookmarked,
    onSharded: recordApexShard,
  });
  const isOwner = !readOnly && Boolean(user?.username && user.username === post.author.username);
  const canReport = !readOnly && canReportPost(user?.username, post.author.username);
  const canVerify = !readOnly && canVerifyPost(user?.username, post);
  const [isVerifyOpen, setIsVerifyOpen] = useState(false);
  const menuTriggerRef = useRef<HTMLButtonElement>(null);
  const [isReportOpen, setIsReportOpen] = useState(false);
  const [isEditOpen, setIsEditOpen] = useState(false);
  const [editTitle, setEditTitle] = useState(post.title || "");
  const [editCaption, setEditCaption] = useState(post.caption || "");
  const [isSavingEdit, setIsSavingEdit] = useState(false);
  const [editError, setEditError] = useState<string | null>(null);
  const [isDeleteConfirmOpen, setIsDeleteConfirmOpen] = useState(false);
  const [isDeleting, setIsDeleting] = useState(false);
  const [deleteError, setDeleteError] = useState<string | null>(null);
  const [isFollowing, setIsFollowing] = useState(false);
  const [copiedLink, setCopiedLink] = useState(false);
  const [spoilerRevealed, setSpoilerRevealed] = useState(false);
  const [isImagePreviewOpen, setIsImagePreviewOpen] = useState(false);

  const toggleShard = () => {
    if (!readOnly) void toggleShardAction();
  };
  const toggleBookmark = () => {
    if (!readOnly) void toggleBookmarkAction();
  };
  // Single tap opens the preview; double tap shards without also opening it.
  const handleImageTap = useDoubleTap(() => setIsImagePreviewOpen(true), toggleShard);

  const toggleFollow = () => {
    setIsFollowing((prev) => !prev);
  };

  const handleCopyLink = async () => {
    const postUrl = typeof window !== "undefined" ? `${window.location.origin}/post/${post.id}` : `/post/${post.id}`;
    if (typeof navigator !== "undefined" && navigator.clipboard) {
      try {
        await navigator.clipboard.writeText(postUrl);
        setCopiedLink(true);
        setTimeout(() => setCopiedLink(false), 2000);
      } catch {
        // Fallback or permission rejected
      }
    }
  };

  if (isDeleted) return null;

  const pollViews = poll ? pollOptionViews(poll, selectedPollOption) : [];
  const hasVoted = selectedPollOption !== null;
  const isFlat = variant === "flat";
  const shownClan = hideClanLabel ? null : post.clan;
  const hasMetaLabel = Boolean(shownClan || post.isMembersOnly || post.isSealed);
  const Wrapper = isFlat ? "article" : Card;
  const wrapperClass = isFlat
    ? "flex flex-col gap-3 border-b border-border/60 py-4 px-1 sm:px-3"
    : "rounded-[20px] md:rounded-[24px] bg-card p-4 sm:p-5 md:p-6 shadow-xl flex flex-col gap-3.5 md:gap-4 border border-border/50 transition-all hover:border-border/80";

  return (
    <Wrapper ref={viewRef} className={wrapperClass}>
      {post.isBoosted && (
        <p className="text-xs text-muted-foreground font-medium -mb-1.5">
          Discovered in The Apex
        </p>
      )}
      {/* 1. Author & Clan Header */}
      <div className="flex items-center justify-between gap-2">
        <div className="flex items-center gap-2.5 md:gap-3 min-w-0">
          <Link href={`/profile/${post.author.username}`} className="relative shrink-0 group/avatar">
            {isFlat ? (
              <div className="size-8 rounded-full overflow-hidden relative bg-secondary ring-1 ring-border">
                {post.author.avatar && (
                  <Image
                    src={post.author.avatar}
                    alt={post.author.name}
                    fill
                    className="object-cover rounded-full"
                  />
                )}
              </div>
            ) : (
              <div className="p-[2px] rounded-full bg-gradient-to-tr from-primary via-accent to-primary group-hover/avatar:brightness-110 transition-all flex items-center justify-center">
                <div className="w-10 h-10 md:w-11 md:h-11 rounded-full overflow-hidden relative bg-secondary">
                  {post.author.avatar && (
                    <Image
                      src={post.author.avatar}
                      alt={post.author.name}
                      fill
                      className="object-cover rounded-full"
                    />
                  )}
                </div>
              </div>
            )}
          </Link>

          <div className="min-w-0">
            <div className="flex items-center gap-1.5 min-w-0">
              <Link
                href={`/profile/${post.author.username}`}
                className={`font-heading font-bold text-foreground hover:underline cursor-pointer truncate ${
                  isFlat ? "text-sm" : "text-xs md:text-sm"
                }`}
              >
                {post.author.username || post.author.name}
              </Link>
              {!isFlat && <PostBadges {...post} />}
            </div>
            <div className="flex items-center gap-1.5 text-[11px] md:text-xs text-muted-foreground mt-0.5 min-w-0 truncate">
              {hasMetaLabel && (
                <>
                  <PostClanLabel
                    clan={shownClan}
                    isMembersOnly={post.isMembersOnly}
                    isSealed={post.isSealed}
                    className="truncate"
                  />
                  <span aria-hidden="true" className="shrink-0">·</span>
                </>
              )}
              <span className="shrink-0">{post.timeAgo}</span>
              {isFlat && post.category && (
                <>
                  <span aria-hidden="true" className="shrink-0">·</span>
                  <span className="truncate">{post.category}</span>
                </>
              )}
            </div>
          </div>
        </div>

        {/* Action Button: Follow + More Actions Dropdown */}
        {!readOnly && (
        <div className="flex items-center gap-1.5 md:gap-2 shrink-0">
          {!isOwner && (
            <Button
              size="sm"
              onClick={toggleFollow}
              aria-label={isFollowing ? `Following ${post.author.username}` : `Follow ${post.author.username}`}
              className={`rounded-[8px] font-semibold px-3 md:px-3.5 h-7 md:h-8 text-[11px] md:text-xs shadow-sm border-0 transition-all cursor-pointer active:scale-95 flex items-center gap-1 ${
                isFollowing
                  ? "bg-secondary text-foreground hover:bg-secondary/80"
                  : "text-primary-foreground hover:brightness-110"
              }`}
              style={isFollowing ? undefined : { background: "var(--gradient-btn)" }}
            >
              {isFollowing ? (
                <>
                  <UserCheck className="w-3.5 h-3.5" />
                  <span>Following</span>
                </>
              ) : (
                <>
                  <UserPlus className="w-3.5 h-3.5" />
                  <span>Follow</span>
                </>
              )}
            </Button>
          )}

          {/* More Actions Dropdown */}
          <DropdownMenu>
            <DropdownMenuTrigger
              ref={menuTriggerRef}
              aria-label="More options for this post"
              className="w-7 h-7 md:w-8 md:h-8 rounded-lg text-muted-foreground hover:text-foreground hover:bg-secondary/60 flex items-center justify-center cursor-pointer transition-colors focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-primary"
            >
              <MoreHorizontal aria-hidden="true" focusable="false" className="w-4 h-4" />
            </DropdownMenuTrigger>
            <DropdownMenuContent align="end" className="w-48 bg-card border-border/80 shadow-xl rounded-xl p-1">
              <DropdownMenuItem onClick={handleCopyLink} className="cursor-pointer">
                <Copy className="w-4 h-4 mr-2" />
                <span>{copiedLink ? "Link Copied!" : "Copy link"}</span>
              </DropdownMenuItem>
              <DropdownMenuItem onClick={toggleBookmark} className="cursor-pointer">
                <Bookmark className={`w-4 h-4 mr-2 ${isBookmarked ? "text-primary fill-primary" : ""}`} />
                <span>{isBookmarked ? "Remove bookmark" : "Bookmark post"}</span>
              </DropdownMenuItem>
              {isOwner && (
                <>
                  <DropdownMenuSeparator className="bg-border/60" />
                  <DropdownMenuItem
                    onClick={() => {
                      // Start from the current saved values, not the original props.
                      setEditTitle(postTitle);
                      setEditCaption(postCaption);
                      setEditError(null);
                      setIsEditOpen(true);
                    }}
                    className="cursor-pointer"
                  >
                    <Pencil className="w-4 h-4 mr-2" />
                    <span>Edit post</span>
                  </DropdownMenuItem>
                  {canVerify && (
                    <DropdownMenuItem onClick={() => setIsVerifyOpen(true)} className="cursor-pointer">
                      <BadgeCheck className="w-4 h-4 mr-2" />
                      <span>Verify as OC</span>
                    </DropdownMenuItem>
                  )}
                  <DropdownMenuItem
                    variant="destructive"
                    onClick={() => {
                      setDeleteError(null);
                      setIsDeleteConfirmOpen(true);
                    }}
                    className="cursor-pointer"
                  >
                    <Trash2 className="w-4 h-4 mr-2" />
                    <span>Delete post</span>
                  </DropdownMenuItem>
                </>
              )}
              {menuItems}
              {(post.clan || canReport) && <DropdownMenuSeparator className="bg-border/60" />}
              {post.clan && (
                <DropdownMenuItem disabled className="cursor-not-allowed opacity-60">
                  <VolumeX className="w-4 h-4 mr-2 text-muted-foreground" />
                  <span className="truncate">Mute {post.clan.name}</span>
                </DropdownMenuItem>
              )}
              {canReport && (
                <DropdownMenuItem
                  variant="destructive"
                  onClick={() => setIsReportOpen(true)}
                  className="cursor-pointer"
                >
                  <Flag className="w-4 h-4 mr-2" />
                  <span>Report post</span>
                </DropdownMenuItem>
              )}
            </DropdownMenuContent>
          </DropdownMenu>
        </div>
        )}
      </div>

      {/* Spoiler Wrapper: blurs entire post body (media + title + caption + poll) */}
      <div className="relative">
        {post.spoilerSafeFor && !spoilerRevealed && (
          <div className="absolute inset-0 z-10 rounded-2xl bg-background/80 backdrop-blur-md flex flex-col items-center justify-center gap-3 p-6 text-center">
            <ShieldAlert className="w-8 h-8 text-primary" />
            <div className="space-y-1">
              <p className="font-heading font-bold text-sm text-foreground">
                Spoiler Warning
              </p>
              <p className="text-xs text-muted-foreground">
                Safe for {post.spoilerSafeFor}
              </p>
            </div>
            <Button
              type="button"
              size="sm"
              variant="secondary"
              onClick={() => setSpoilerRevealed(true)}
              className="rounded-full px-4 text-xs font-semibold cursor-pointer"
            >
              Reveal Spoiler
            </Button>
          </div>
        )}
        <div className={`flex flex-col gap-3 ${post.spoilerSafeFor && !spoilerRevealed ? "blur-md select-none pointer-events-none" : ""}`}>
      {/* 2. Title + Caption sit above media in flat mode; media sits above in card mode */}
      {post.imageUrl?.trim() && (
        <button
          type="button"
          onClick={handleImageTap}
          aria-label="Open image preview (double-tap to Soul Shard)"
          className={`relative block w-full overflow-hidden bg-secondary group select-none cursor-pointer touch-manipulation focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-primary ${
            isFlat
              ? "order-2 aspect-[4/3] max-h-[460px] rounded-xl"
              : "aspect-square sm:aspect-[4/3] md:h-[460px] xl:h-[520px] rounded-xl md:rounded-2xl"
          }`}
        >
          <Image
            src={post.imageUrl}
            alt={postTitle || postCaption || "Post media"}
            fill
            placeholder={post.blurDataUrl ? "blur" : "empty"}
            blurDataURL={post.blurDataUrl || undefined}
            className="object-cover group-hover:scale-[1.01] transition-transform duration-300"
            priority={priority}
            unoptimized
          />

        {/* Double-tap large centered flame animation */}
        {isAnimating && (
          <span className="absolute inset-0 flex items-center justify-center pointer-events-none z-20" aria-hidden="true">
            <span className="animate-shard-pop drop-shadow-xl drop-shadow-primary/80">
              <SoulShardIcon filled className="w-24 h-24 text-primary" />
            </span>
          </span>
        )}

        {/* Top-Right: Category Badge (card mode only; flat mode shows it in header metadata) */}
        {!isFlat && (
          <Badge
            className="absolute top-4 right-4 pointer-events-none rounded-lg flex items-center gap-1.5 border border-border/60 bg-card/85 backdrop-blur-md px-3 py-1 shadow-lg text-xs font-semibold text-foreground"
          >
            <span>{post.category}</span>
          </Badge>
        )}

        {/* Top-Left: Progress-Gated Spoiler Warning Badge */}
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

      {/* 3. Title, Caption, Poll & Hashtags */}
      <div
        onDoubleClick={toggleShard}
        className={`relative flex flex-col gap-1.5 select-none cursor-pointer ${isFlat ? "order-1" : "gap-2"}`}
      >
        {!post.imageUrl && isAnimating && (
          <div className="absolute inset-0 flex items-center justify-center pointer-events-none z-20" aria-hidden="true">
            <SoulShardIcon filled className="w-16 h-16 text-primary animate-ping opacity-75 drop-shadow-xl drop-shadow-primary/85" />
          </div>
        )}
        {postTitle && (
          <h3 className={`font-heading text-foreground leading-snug ${isFlat ? "text-[15px] font-semibold tracking-tight" : "text-base md:text-lg font-bold"}`}>
            {postTitle}
          </h3>
        )}

        {postCaption && (
          <p className={`leading-relaxed ${isFlat ? "line-clamp-3 text-sm text-muted-foreground" : "text-xs md:text-sm text-foreground/85"}`}>
            {postCaption}
          </p>
        )}
        {isFlat && !readOnly && postCaption.length > 140 && (
          <Link
            href={`/post/${post.id}`}
            className="self-start text-xs font-medium text-muted-foreground hover:text-foreground hover:underline"
          >
            see more
          </Link>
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
                disabled={readOnly || hasVoted || isVoting}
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
        </div>
      </div>

      {/* Flat mode: quiet badge strip below content, keeping the author header strictly 2 lines */}
      {isFlat &&
        Boolean(
          post.isApexGallery ||
            post.apexChampion ||
            post.isVerifiedOc ||
            post.provenance === "repost" ||
            post.provenance === "ai_assisted" ||
            post.provenance === "ai_generated",
        ) && (
          <div className="flex flex-wrap items-center gap-1.5 pt-0.5">
            <PostBadges {...post} />
          </div>
        )}

      {/* 4. Action Bar: Soul Shard with Burst Animation */}
      <div className="flex items-center justify-between pt-1 gap-2">
        <div className="flex items-center gap-1 sm:gap-1.5 md:gap-2 flex-wrap min-w-0">
          {/* Soul Shard Button with spark particles */}
          <div className="relative">
            <Button
              variant="ghost"
              size="sm"
              onClick={toggleShard}
              disabled={readOnly}
              aria-label={sharded ? "Remove Soul Shard" : "Ignite Soul Shard"}
              aria-pressed={sharded}
              className={`relative h-8 px-1.5 gap-1.5 rounded-xl transition-all group overflow-visible hover:bg-transparent active:scale-95 ${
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
                {shardsCount.toLocaleString()}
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
          </div>

          {/* Comment with Count */}
          {readOnly ? (
            <span className="h-8 px-2 sm:px-2.5 inline-flex items-center gap-1.5 text-muted-foreground">
              <MessageCircle aria-hidden="true" focusable="false" className="w-4 h-4 md:w-5 md:h-5 stroke-[2]" />
              <span className="text-xs font-semibold">{post.commentsCount}</span>
            </span>
          ) : (
            <Button
              variant="ghost"
              size="sm"
              nativeButton={false}
              render={<Link href={`/post/${post.id}`} />}
              aria-label={`${post.commentsCount} comments`}
              className="h-8 px-2 sm:px-2.5 gap-1.5 text-foreground hover:text-primary hover:bg-primary/10 rounded-xl transition-all"
            >
              <MessageCircle aria-hidden="true" focusable="false" className="w-4 h-4 md:w-5 md:h-5 stroke-[2]" />
              <span className="text-xs font-semibold">{post.commentsCount}</span>
            </Button>
          )}

          {/* Native Share (with clipboard fallback) */}
          <button
            type="button"
            aria-label="Share post"
            disabled={readOnly}
            onClick={async () => {
              const url =
                typeof window !== "undefined"
                  ? `${window.location.origin}/post/${post.id}`
                  : `/post/${post.id}`;
              if (typeof navigator !== "undefined" && navigator.share) {
                try {
                  await navigator.share({
                    title: postTitle || postCaption || "SenkaiHub Post",
                    url,
                  });
                  return;
                } catch {
                  // User cancelled or share failed; fall back to copy
                }
              }
              if (typeof navigator !== "undefined" && navigator.clipboard) {
                await navigator.clipboard.writeText(url).catch(() => {});
              }
            }}
            className="w-8 h-8 rounded-xl text-foreground hover:text-primary hover:bg-primary/10 flex items-center justify-center cursor-pointer transition-colors focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-primary disabled:opacity-50 disabled:cursor-default"
          >
            <Send aria-hidden="true" focusable="false" className="w-4 h-4 stroke-[2]" />
          </button>
        </div>

        {/* Right side: Views Count & Bookmark */}
        <div className="flex items-center gap-2.5 sm:gap-3 shrink-0">
          <div className={`flex items-center gap-1.5 text-xs text-muted-foreground font-medium ${isFlat ? "hidden sm:flex" : ""}`}>
            <Eye aria-hidden="true" focusable="false" className="w-4 h-4 text-accent stroke-[2]" />
            <span className="font-semibold text-foreground/80">{post.viewsCount} views</span>
          </div>
          <Button
            variant="ghost"
            size="icon"
            onClick={toggleBookmark}
            disabled={readOnly}
            aria-label={isBookmarked ? "Remove bookmark" : "Bookmark post"}
            aria-pressed={isBookmarked}
            className={`w-8 h-8 rounded-lg transition-all shrink-0 active:scale-90 ${
              isBookmarked
                ? "text-primary hover:text-primary/90"
                : "text-muted-foreground hover:text-foreground"
            }`}
          >
            <Bookmark
              aria-hidden="true"
              focusable="false"
              className={`w-4 h-4 stroke-[2] ${isBookmarked ? "fill-primary" : ""}`}
            />
          </Button>
        </div>
      </div>

      {/* 5. View All Comments Trigger */}
      {!readOnly && post.commentsCount > 0 && (
        <Link
          href={`/post/${post.id}`}
          className="text-xs text-muted-foreground hover:text-foreground cursor-pointer -mt-1 font-medium inline-block"
        >
          View all {post.commentsCount} comments
        </Link>
      )}

      {post.imageUrl?.trim() && (
        <Dialog open={isImagePreviewOpen} onOpenChange={setIsImagePreviewOpen}>
          <DialogContent className="max-w-4xl w-[95vw] p-2 sm:p-4 bg-background/95 border-border/60 rounded-2xl">
            <DialogTitle className="sr-only">
              {postTitle || postCaption || "Full image preview"}
            </DialogTitle>
            <div className="relative w-full h-[75vh] max-h-[800px]">
              <Image
                src={post.imageUrl}
                alt={postTitle || postCaption || "Full image preview"}
                fill
                className="object-contain"
                unoptimized
              />
            </div>
          </DialogContent>
        </Dialog>
      )}
      {canReport && (
        <ReportPostDialogContainer
          postId={post.id}
          open={isReportOpen}
          onOpenChange={setIsReportOpen}
          returnFocusRef={menuTriggerRef}
        />
      )}
      {canVerify && (
        <VerifyOcDialogContainer
          postId={post.id}
          open={isVerifyOpen}
          onOpenChange={setIsVerifyOpen}
          returnFocusRef={menuTriggerRef}
        />
      )}
      {isOwner && (
        <Dialog open={isEditOpen} onOpenChange={setIsEditOpen}>
          <DialogContent className="max-w-md w-[95vw] p-5 bg-card border-border/80 rounded-2xl">
            <DialogTitle className="text-base font-bold">Edit Post</DialogTitle>
            <form
              onSubmit={async (e) => {
                e.preventDefault();
                if (!editTitle.trim() || isSavingEdit) return;
                setIsSavingEdit(true);
                setEditError(null);
                try {
                  await editPost({ title: editTitle.trim(), caption: editCaption.trim() });
                  setIsEditOpen(false);
                } catch (err) {
                  setEditError(errorText(err, "Could not save your changes."));
                } finally {
                  setIsSavingEdit(false);
                }
              }}
              className="flex flex-col gap-3 mt-2"
            >
              <div className="flex flex-col gap-1.5">
                <Label htmlFor={`edit-title-${post.id}`} className="text-xs text-muted-foreground">
                  Title
                </Label>
                <Input
                  id={`edit-title-${post.id}`}
                  type="text"
                  value={editTitle}
                  onChange={(e) => setEditTitle(e.target.value)}
                  maxLength={120}
                  placeholder="Post title"
                />
              </div>
              <div className="flex flex-col gap-1.5">
                <Label htmlFor={`edit-caption-${post.id}`} className="text-xs text-muted-foreground">
                  Caption
                </Label>
                <Textarea
                  id={`edit-caption-${post.id}`}
                  value={editCaption}
                  onChange={(e) => setEditCaption(e.target.value)}
                  maxLength={2000}
                  rows={4}
                  placeholder="Caption"
                  className="resize-none"
                />
              </div>
              {editError && (
                <p role="alert" className="text-xs text-destructive">
                  {editError}
                </p>
              )}
              <div className="flex justify-end gap-2">
                <Button type="button" variant="ghost" size="sm" onClick={() => setIsEditOpen(false)}>
                  Cancel
                </Button>
                <Button type="submit" size="sm" disabled={isSavingEdit || !editTitle.trim()}>
                  {isSavingEdit ? "Saving..." : "Save"}
                </Button>
              </div>
            </form>
          </DialogContent>
        </Dialog>
      )}
      {isOwner && (
        <Dialog open={isDeleteConfirmOpen} onOpenChange={setIsDeleteConfirmOpen}>
          <DialogContent className="max-w-sm w-[95vw] p-5 bg-card border-border/80 rounded-2xl">
            <DialogTitle className="text-base font-bold">Delete post?</DialogTitle>
            <p className="text-xs sm:text-sm text-muted-foreground mt-1">
              This action cannot be undone. Your post and its comments will be permanently removed.
            </p>
            {deleteError && (
              <p role="alert" className="text-xs text-destructive mt-2">
                {deleteError}
              </p>
            )}
            <div className="flex justify-end gap-2 mt-4">
              <Button
                type="button"
                variant="ghost"
                size="sm"
                onClick={() => setIsDeleteConfirmOpen(false)}
                disabled={isDeleting}
              >
                Cancel
              </Button>
              <Button
                type="button"
                variant="destructive"
                size="sm"
                disabled={isDeleting}
                onClick={async () => {
                  setIsDeleting(true);
                  setDeleteError(null);
                  try {
                    await removePost();
                    setIsDeleteConfirmOpen(false);
                  } catch (err) {
                    setDeleteError(errorText(err, "Could not delete the post."));
                  } finally {
                    setIsDeleting(false);
                  }
                }}
              >
                {isDeleting ? "Deleting..." : "Delete"}
              </Button>
            </div>
          </DialogContent>
        </Dialog>
      )}
    </Wrapper>
  );
}
