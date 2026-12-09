"use client";

import { useState, useSyncExternalStore } from "react";
import Image from "next/image";
import Link from "next/link";
import { 
  MessageCircle, 
  Send, 
  Bookmark, 
  MoreHorizontal,
  Pencil,
  Trash2, 
  Eye, 
  ShieldAlert,
  Copy,
  Check,
  UserCheck,
  UserPlus,
  Flag,
  VolumeX,
  Share2,
  BarChart2
} from "lucide-react";
import { Avatar, AvatarFallback, AvatarImage } from "@/components/ui/avatar";
import { Button } from "@/components/ui/button";
import { Input } from "@/components/ui/input";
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
import {
  Popover,
  PopoverContent,
  PopoverTrigger,
} from "@/components/ui/popover";
import { SoulShardIcon } from "@/components/icons/soul-shard-icon";
import { PostItem } from "../model/feed-types";
import { togglePostShard, votePostPoll } from "../api/feed-api";
import { usePostView } from "../hooks/usePostView";
import { usePostActions } from "../hooks/usePostActions";
import { useCurrentUser } from "@/features/auth";
import { createPostComment } from "@/features/comments/api/comment-api";

interface FeedPostCardProps {
  post: PostItem;
}

const sparks = [
  { id: 1, tx: "-14px", ty: "-22px", size: "w-1.5 h-1.5" },
  { id: 2, tx: "14px", ty: "-20px", size: "w-2 h-2" },
  { id: 3, tx: "-20px", ty: "-4px", size: "w-1 h-1" },
  { id: 4, tx: "20px", ty: "-2px", size: "w-1.5 h-1.5" },
  { id: 5, tx: "0px", ty: "-26px", size: "w-2 h-2" },
];

export function FeedPostCard({ post }: FeedPostCardProps) {
  const viewRef = usePostView(post.id);
  const { user } = useCurrentUser();
  const { title: postTitle, caption: postCaption, isDeleted, editPost, removePost } = usePostActions(post);
  const isOwner = Boolean(user?.username && user.username === post.author.username);
  const [isEditOpen, setIsEditOpen] = useState(false);
  const [editTitle, setEditTitle] = useState(post.title || "");
  const [editCaption, setEditCaption] = useState(post.caption || "");
  const [isSavingEdit, setIsSavingEdit] = useState(false);
  const [isDeleteConfirmOpen, setIsDeleteConfirmOpen] = useState(false);
  const [isDeleting, setIsDeleting] = useState(false);
  const [sharded, setSharded] = useState(Boolean(post.isSharded));
  const [shardsCount, setShardsCount] = useState(post.likesCount);
  const [isAnimating, setIsAnimating] = useState(false);
  const [isFollowing, setIsFollowing] = useState(false);
  const [isBookmarked, setIsBookmarked] = useState(Boolean(post.isBookmarked));
  const [copiedLink, setCopiedLink] = useState(false);
  const [shareOpen, setShareOpen] = useState(false);
  const [commentInput, setCommentInput] = useState("");
  const [selectedPollOption, setSelectedPollOption] = useState<string | null>(
    post.userVoteOptionId ? String(post.userVoteOptionId) : null
  );
  const [spoilerRevealed, setSpoilerRevealed] = useState(false);
  const [isImagePreviewOpen, setIsImagePreviewOpen] = useState(false);
  const [commentsCount, setCommentsCount] = useState(post.commentsCount);
  const [recentComments, setRecentComments] = useState<
    { id: number; authorName: string; content: string }[]
  >([]);

  const toggleShard = async () => {
    const nextSharded = !sharded;
    const prevCount = shardsCount;
    setSharded(nextSharded);
    setShardsCount((prev) => (nextSharded ? prev + 1 : Math.max(0, prev - 1)));
    if (nextSharded) {
      setIsAnimating(true);
      setTimeout(() => setIsAnimating(false), 600);
    }

    try {
      const res = await togglePostShard(post.id);
      setSharded(res.sharded);
      setShardsCount(res.likes_count);
    } catch {
      setSharded(!nextSharded);
      setShardsCount(prevCount);
    }
  };

  const toggleFollow = () => {
    setIsFollowing((prev) => !prev);
  };

  const toggleBookmark = () => {
    setIsBookmarked((prev) => !prev);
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

  const handleQuickCommentSubmit = async (e: React.FormEvent) => {
    e.preventDefault();
    const text = commentInput.trim();
    if (!text) return;

    setCommentInput("");
    try {
      const created = await createPostComment(post.id, text);
      setRecentComments((prev) => [
        ...prev,
        {
          id: created.id,
          authorName: created.author.display_name || created.author.username,
          content: created.content,
        },
      ]);
      setCommentsCount((c) => c + 1);
    } catch {
      setCommentInput(text);
    }
  };

  if (isDeleted) return null;

  return (
    <Card ref={viewRef} className="rounded-[20px] md:rounded-[24px] bg-card p-4 sm:p-5 md:p-6 shadow-xl flex flex-col gap-3.5 md:gap-4 border border-border/50 transition-all hover:border-border/80">
      {/* 1. Author & Clan Header */}
      <div className="flex items-center justify-between">
        <div className="flex items-center gap-2.5 md:gap-3 min-w-0">
          <Link href={`/profile/${post.author.username || "altersky"}`} className="relative shrink-0 group/avatar">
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
            <div className="flex items-center gap-1.5 md:gap-2">
              <Link 
                href={`/profile/${post.author.username || "altersky"}`}
                className="font-heading font-bold text-xs md:text-sm text-foreground hover:underline cursor-pointer truncate"
              >
                {post.author.username || post.author.name || "altersky"}
              </Link>
            </div>
            <div className="flex items-center gap-1.5 text-[11px] md:text-xs text-muted-foreground mt-0.5 truncate">
              <span className="truncate">{post.author.clan || "Public Feed"}</span>
              <span>•</span>
              <span className="shrink-0">{post.timeAgo}</span>
            </div>
          </div>
        </div>

        {/* Action Button: Follow + More Actions Dropdown */}
        <div className="flex items-center gap-1.5 md:gap-2 shrink-0">
          <Button
            size="sm"
            onClick={toggleFollow}
            aria-label={isFollowing ? `Following ${post.author.username}` : `Follow ${post.author.username}`}
            className={`rounded-lg font-semibold px-3 md:px-4 h-7 md:h-8 text-[11px] md:text-xs shadow-md border-0 transition-all cursor-pointer active:scale-95 flex items-center gap-1 ${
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

          {/* More Actions Dropdown */}
          <DropdownMenu>
            <DropdownMenuTrigger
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
                      setEditTitle(post.title || "");
                      setEditCaption(post.caption || "");
                      setIsEditOpen(true);
                    }}
                    className="cursor-pointer"
                  >
                    <Pencil className="w-4 h-4 mr-2" />
                    <span>Edit post</span>
                  </DropdownMenuItem>
                  <DropdownMenuItem
                    variant="destructive"
                    onClick={() => setIsDeleteConfirmOpen(true)}
                    className="cursor-pointer"
                  >
                    <Trash2 className="w-4 h-4 mr-2" />
                    <span>Delete post</span>
                  </DropdownMenuItem>
                </>
              )}
              <DropdownMenuSeparator className="bg-border/60" />
              <DropdownMenuItem disabled className="cursor-not-allowed opacity-60">
                <VolumeX className="w-4 h-4 mr-2 text-muted-foreground" />
                <span>Mute {post.author.clan}</span>
              </DropdownMenuItem>
              <DropdownMenuItem disabled variant="destructive" className="cursor-not-allowed opacity-60">
                <Flag className="w-4 h-4 mr-2" />
                <span>Report post</span>
              </DropdownMenuItem>
            </DropdownMenuContent>
          </DropdownMenu>
        </div>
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
      {/* 2. Feed Media with Double-Click Shard Support (only when imageUrl is present) */}
      {post.imageUrl?.trim() && (
        <div 
          onClick={() => setIsImagePreviewOpen(true)}
          onDoubleClick={toggleShard}
          className="relative w-full aspect-square sm:aspect-[4/3] md:h-[460px] xl:h-[520px] rounded-xl md:rounded-2xl overflow-hidden bg-secondary group select-none cursor-pointer"
        >
          <Image
            src={post.imageUrl}
            alt={post.title || post.caption || "Post media"}
            fill
            placeholder={post.blurDataUrl ? "blur" : "empty"}
            blurDataURL={post.blurDataUrl || undefined}
            className="object-cover group-hover:scale-[1.01] transition-transform duration-300"
            priority
            unoptimized
          />
        
        {/* Double-tap large centered flame animation */}
        {isAnimating && (
          <div className="absolute inset-0 flex items-center justify-center pointer-events-none z-20" aria-hidden="true">
            <div className="animate-shard-pop drop-shadow-[0_0_25px_rgba(255,42,54,0.8)]">
              <SoulShardIcon filled className="w-24 h-24 text-primary" />
            </div>
          </div>
        )}
        
        {/* Top-Right: Category Badge */}
        <Badge 
          className="absolute top-4 right-4 bg-card/85 backdrop-blur-md px-3 py-1 rounded-lg flex items-center gap-1.5 border border-border/60 shadow-lg text-xs font-semibold text-foreground pointer-events-none"
        >
          <span>{post.category}</span>
        </Badge>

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
      </div>
      )}

      {/* 3. Title, Caption, Poll & Hashtags */}
      <div
        onDoubleClick={toggleShard}
        className="relative flex flex-col gap-2 select-none cursor-pointer"
      >
        {!post.imageUrl && isAnimating && (
          <div className="absolute inset-0 flex items-center justify-center pointer-events-none z-20" aria-hidden="true">
            <SoulShardIcon filled className="w-16 h-16 text-primary animate-ping opacity-75 drop-shadow-[0_0_24px_rgba(255,42,54,0.85)]" />
          </div>
        )}
        {postTitle && (
          <h3 className="font-heading font-bold text-base md:text-lg text-foreground leading-snug">
            {postTitle}
          </h3>
        )}

        {postCaption && (
          <p className="text-xs md:text-sm leading-relaxed text-foreground/85">
            {postCaption}
          </p>
        )}

        {post.poll && post.poll.options.length > 0 && (
          <div className="flex flex-col gap-2.5 my-1.5 p-3.5 rounded-xl bg-secondary/30 border border-border/60">
            <div className="flex items-center justify-between text-xs font-semibold text-foreground">
              <span className="inline-flex items-center gap-1.5 text-primary">
                <BarChart2 className="w-3.5 h-3.5" />
                Poll
              </span>
              <span className="text-[11px] font-normal text-muted-foreground">
                {post.poll.duration} left
              </span>
            </div>
            {post.poll.options.map((opt) => {
              const totalVotes = post.poll!.totalVotes + (selectedPollOption ? 1 : 0);
              const optVotes = opt.votes + (selectedPollOption === opt.id ? 1 : 0);
              const pct = totalVotes > 0 ? Math.round((optVotes / totalVotes) * 100) : 0;
              const isSelected = selectedPollOption === opt.id;

              return (
                <button
                  key={opt.id}
                  type="button"
                  disabled={selectedPollOption !== null}
                  onClick={async () => {
                    if (selectedPollOption !== null) return;
                    const prev = selectedPollOption;
                    setSelectedPollOption(opt.id);
                    try {
                      await votePostPoll(post.id, Number(opt.id));
                    } catch {
                      setSelectedPollOption(prev);
                    }
                  }}
                  className={`relative overflow-hidden w-full min-h-[40px] px-3.5 py-2 rounded-lg border text-left text-xs md:text-sm font-medium transition-colors cursor-pointer flex items-center justify-between gap-2 ${
                    isSelected
                      ? "border-primary/60 text-foreground"
                      : "border-border/50 text-foreground/90 hover:bg-secondary/50"
                  }`}
                >
                  {selectedPollOption && (
                    <span
                      className={`absolute inset-y-0 left-0 transition-all duration-300 ${
                        isSelected ? "bg-primary/20" : "bg-secondary/50"
                      }`}
                      style={{ width: `${pct}%` }}
                      aria-hidden="true"
                    />
                  )}
                  <span className="relative z-10 truncate">{opt.text}</span>
                  {selectedPollOption && (
                    <span className="relative z-10 text-xs font-semibold tabular-nums text-muted-foreground shrink-0">
                      {pct}%
                    </span>
                  )}
                </button>
              );
            })}
            <div className="flex items-center justify-between text-[11px] text-muted-foreground pt-0.5 px-0.5">
              <span>
                {(post.poll.totalVotes + (selectedPollOption ? 1 : 0)).toLocaleString()} votes
              </span>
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

      {/* 4. Action Bar: Soul Shard with Burst Animation */}
      <div className="flex items-center justify-between pt-1 gap-2">
        <div className="flex items-center gap-1 sm:gap-1.5 md:gap-2 flex-wrap min-w-0">
          {/* Soul Shard Button with spark particles */}
          <div className="relative">
            <Button
              variant="ghost"
              size="sm"
              onClick={toggleShard}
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
                    sharded ? "text-primary filter drop-shadow-[0_0_8px_rgba(255,42,54,0.5)]" : "text-muted-foreground group-hover:text-primary"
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
          <Link href={`/post/${post.id}`}>
            <Button
              variant="ghost"
              size="sm"
              aria-label={`${commentsCount} comments`}
              className="h-8 px-2 sm:px-2.5 gap-1.5 text-foreground hover:text-primary hover:bg-primary/10 rounded-xl transition-all"
            >
              <MessageCircle aria-hidden="true" focusable="false" className="w-4 h-4 md:w-5 md:h-5 stroke-[2]" />
              <span className="text-xs font-semibold">{commentsCount}</span>
            </Button>
          </Link>

          {/* Native Share (with clipboard fallback) */}
          <button
            type="button"
            aria-label="Share post"
            onClick={async () => {
              const url =
                typeof window !== "undefined"
                  ? `${window.location.origin}/post/${post.id}`
                  : `/post/${post.id}`;
              if (typeof navigator !== "undefined" && navigator.share) {
                try {
                  await navigator.share({
                    title: post.title || post.caption || "SenkaiHub Post",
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
            className="w-8 h-8 rounded-xl text-foreground hover:text-primary hover:bg-primary/10 flex items-center justify-center cursor-pointer transition-colors focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-primary"
          >
            <Send aria-hidden="true" focusable="false" className="w-4 h-4 stroke-[2]" />
          </button>
        </div>

        {/* Right side: Views Count & Bookmark */}
        <div className="flex items-center gap-2.5 sm:gap-3 shrink-0">
          <div className="flex items-center gap-1.5 text-xs text-muted-foreground font-medium">
            <Eye aria-hidden="true" focusable="false" className="w-4 h-4 text-accent stroke-[2]" />
            <span className="font-semibold text-foreground/80">{post.viewsCount} views</span>
          </div>
          <Button 
            variant="ghost" 
            size="icon" 
            onClick={toggleBookmark}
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

      {/* 4. Social Proof / Sharded By */}
      <div className="flex items-center gap-2.5 text-xs text-foreground font-medium">
        <div className="flex -space-x-2">
          <div className="inline-block h-6 w-6 rounded-full ring-2 ring-card bg-secondary overflow-hidden relative">
            <Image src={post.topLikedBy.avatar} alt="avatar" fill className="object-cover" />
          </div>
        </div>
        <span>
          Sharded by <strong className="font-bold text-foreground">{post.topLikedBy.username}</strong> and{" "}
          <strong className="font-bold text-foreground">{(post.otherLikesCount + (sharded ? 1 : 0)).toLocaleString()} others</strong>
        </span>
      </div>

      {/* 6. View All Comments Trigger & Inline Added Comments */}
      {commentsCount > 0 && (
        <Link 
          href={`/post/${post.id}`}
          className="text-xs text-muted-foreground hover:text-foreground cursor-pointer -mt-1 font-medium inline-block"
        >
          View all {commentsCount} comments
        </Link>
      )}

      {/* Recently Submitted Comments */}
      {recentComments.length > 0 && (
        <div className="flex flex-col gap-2 pt-1 border-t border-border/30">
          {recentComments.slice(-2).map((c) => (
            <div key={c.id} className="flex items-start gap-2 text-xs min-w-0">
              <span className="font-bold text-foreground shrink-0">{c.authorName}:</span>
              <span className="text-foreground/90 break-words [overflow-wrap:anywhere] min-w-0 flex-1">{c.content}</span>
              <span className="text-[10px] text-muted-foreground ml-auto shrink-0">Just now</span>
            </div>
          ))}
        </div>
      )}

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
      {isOwner && (
        <Dialog open={isEditOpen} onOpenChange={setIsEditOpen}>
          <DialogContent className="max-w-md w-[95vw] p-5 bg-card border-border/80 rounded-2xl">
            <DialogTitle className="text-base font-bold">Edit Post</DialogTitle>
            <form
              onSubmit={async (e) => {
                e.preventDefault();
                if (!editTitle.trim() || isSavingEdit) return;
                setIsSavingEdit(true);
                try {
                  await editPost({ title: editTitle.trim(), caption: editCaption.trim() });
                  setIsEditOpen(false);
                } finally {
                  setIsSavingEdit(false);
                }
              }}
              className="flex flex-col gap-3 mt-2"
            >
              <input
                type="text"
                value={editTitle}
                onChange={(e) => setEditTitle(e.target.value)}
                maxLength={120}
                placeholder="Post title"
                className="w-full px-3 py-2 text-sm rounded-lg bg-secondary/60 border border-border/60 text-foreground"
              />
              <textarea
                value={editCaption}
                onChange={(e) => setEditCaption(e.target.value)}
                maxLength={2000}
                rows={4}
                placeholder="Caption"
                className="w-full px-3 py-2 text-sm rounded-lg bg-secondary/60 border border-border/60 text-foreground resize-none"
              />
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
                  try {
                    await removePost();
                    setIsDeleteConfirmOpen(false);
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
    </Card>
  );
}
