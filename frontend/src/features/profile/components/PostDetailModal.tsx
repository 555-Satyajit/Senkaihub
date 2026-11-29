"use client";

import { useState } from "react";
import Image from "next/image";
import Link from "next/link";
import { 
  X, 
  Bookmark, 
  Eye, 
  Sparkles,
  ShieldAlert,
  Copy,
  Check
} from "lucide-react";
import {
  Dialog,
  DialogContent,
  DialogTitle,
} from "@/components/ui/dialog";
import { Avatar, AvatarFallback, AvatarImage } from "@/components/ui/avatar";
import { Button } from "@/components/ui/button";
import { Badge } from "@/components/ui/badge";
import { SoulShardIcon } from "@/components/icons/soul-shard-icon";
import { CommentThreadContainer } from "@/features/comments";
import { PostItem } from "@/features/feed/model/feed-types";

interface PostDetailModalProps {
  post: PostItem | null;
  open: boolean;
  onOpenChange: (open: boolean) => void;
}

export function PostDetailModal({ post, open, onOpenChange }: PostDetailModalProps) {
  const [activePostId, setActivePostId] = useState(post?.id);
  const [sharded, setSharded] = useState(false);
  const [isBookmarked, setIsBookmarked] = useState(false);
  const [copiedLink, setCopiedLink] = useState(false);

  // If post changed during render, update state directly during render (React recommended pattern)
  if (post?.id && post.id !== activePostId) {
    setActivePostId(post.id);
    setSharded(false);
    setIsBookmarked(false);
    setCopiedLink(false);
  }

  if (!post) return null;

  const shardsCount = post.likesCount + (sharded ? 1 : 0);

  const toggleShard = () => {
    setSharded((prev) => !prev);
  };

  const handleCopy = async () => {
    if (typeof navigator !== "undefined" && navigator.clipboard) {
      try {
        await navigator.clipboard.writeText(`${window.location.origin}/post/${post.id}`);
        setCopiedLink(true);
        setTimeout(() => setCopiedLink(false), 2000);
      } catch {
        // Fallback
      }
    }
  };

  return (
    <Dialog open={open} onOpenChange={onOpenChange}>
      <DialogContent 
        className="!fixed !top-1/2 !left-1/2 !-translate-x-1/2 !-translate-y-1/2 !max-w-[1100px] !w-[94vw] !h-[86vh] !max-h-[760px] p-0 bg-card border-border/80 shadow-2xl rounded-2xl overflow-hidden focus:outline-none !grid !grid-cols-1 md:!grid-cols-12 gap-0"
        showCloseButton={false}
      >
        <DialogTitle className="sr-only">
          Post by {post.author.name}: {post.animeTitle}
        </DialogTitle>

        {/* Left Side: Large Media Lightbox View */}
        <div 
          onDoubleClick={toggleShard}
          className="relative md:col-span-7 xl:col-span-7 bg-background flex items-center justify-center overflow-hidden select-none cursor-pointer h-full min-h-[320px]"
        >
          <Image
            src={post.imageUrl}
            alt={post.caption}
            fill
            sizes="(max-width: 768px) 100vw, 60vw"
            className="object-contain"
            priority
          />

          {/* Top-Right Category Badge */}
          <Badge className="absolute top-4 right-4 bg-background/80 backdrop-blur-md px-3 py-1 text-xs font-semibold text-foreground border border-border/60">
            <Sparkles className="w-3.5 h-3.5 text-accent mr-1.5" />
            {post.category}
          </Badge>

          {/* Spoiler indicator if present */}
          {post.spoilerSafeFor && (
            <Badge className="absolute top-4 left-4 bg-black/80 backdrop-blur-md px-2.5 py-1 text-xs font-bold text-accent border border-accent/40">
              <ShieldAlert className="w-3.5 h-3.5 mr-1" />
              Safe for {post.spoilerSafeFor}
            </Badge>
          )}
        </div>

        {/* Right Side: Reddit/YouTube-Style Full Thread Panel */}
        <div className="md:col-span-5 xl:col-span-5 flex flex-col bg-card border-l border-border/60 h-full overflow-hidden">
          
          {/* 1. Sticky Header: Author info + Close */}
          <div className="h-16 px-4 sm:px-5 border-b border-border/40 flex items-center justify-between shrink-0 bg-card/95 backdrop-blur-md">
            <div className="flex items-center gap-3 min-w-0">
              <Link href={`/profile/${post.author.username}`} className="shrink-0">
                <Avatar className="w-9 h-9 rounded-full ring-1 ring-border">
                  <AvatarImage src={post.author.avatar} alt={post.author.name} />
                  <AvatarFallback>{post.author.name.slice(0, 2)}</AvatarFallback>
                </Avatar>
              </Link>
              <div className="min-w-0">
                <div className="flex items-center gap-1.5">
                  <Link 
                    href={`/profile/${post.author.username}`}
                    className="font-heading font-bold text-xs text-foreground hover:underline truncate"
                  >
                    {post.author.username}
                  </Link>
                  <Badge variant="outline" className="text-[9px] px-1.5 py-0 rounded-md border-border bg-secondary/80 text-foreground shrink-0">
                    {post.author.clan}
                  </Badge>
                </div>
                <span className="text-[11px] text-muted-foreground block truncate">
                  {post.animeTitle}
                </span>
              </div>
            </div>

            <Button
              type="button"
              variant="ghost"
              size="icon"
              onClick={() => onOpenChange(false)}
              aria-label="Close post"
              className="w-8 h-8 rounded-full hover:bg-secondary flex items-center justify-center text-muted-foreground hover:text-foreground transition-colors cursor-pointer"
            >
              <X className="w-4 h-4" />
            </Button>
          </div>

          {/* 2. Scrollable Body: Caption + Full Nested Comment Threads */}
          <div className="flex-1 p-4 sm:p-5 overflow-y-auto flex flex-col gap-4 custom-scrollbar">
            {/* Caption Block */}
            <div className="flex items-start gap-3 pb-3 border-b border-border/30">
              <Avatar className="w-8 h-8 rounded-full shrink-0 mt-0.5">
                <AvatarImage src={post.author.avatar} alt={post.author.name} />
                <AvatarFallback>{post.author.name.slice(0, 2)}</AvatarFallback>
              </Avatar>
              <div className="flex flex-col gap-1 min-w-0 flex-1">
                <p className="text-xs sm:text-[13px] leading-relaxed text-foreground/90 break-words [overflow-wrap:anywhere]">
                  <span className="font-bold text-foreground mr-1.5">{post.author.username}</span>
                  {post.caption}
                </p>
                <div className="flex flex-wrap gap-1.5 mt-1">
                  {post.hashtags.map((tag) => (
                    <span key={tag} className="text-primary text-[11px] font-medium hover:underline cursor-pointer">
                      {tag}
                    </span>
                  ))}
                </div>
                <span className="text-[11px] text-muted-foreground mt-0.5">{post.timeAgo}</span>
              </div>
            </div>

            {/* Complete Reddit-Style Thread Container with nested replies, voting, quotes, spoilers */}
            <div className="w-full">
              <CommentThreadContainer 
                postId={post.id} 
                postOwnerUsername={post.author.username}
              />
            </div>
          </div>

          {/* 3. Action Bar: Soul Shard, Share, Views, Bookmark */}
          <div className="p-3 sm:px-4 border-t border-border/40 bg-secondary/15 flex items-center justify-between shrink-0">
            <div className="flex items-center gap-1.5">
              <Button
                variant="ghost"
                size="sm"
                onClick={toggleShard}
                aria-label="Give Soul Shard"
                aria-pressed={sharded}
                className={`h-8 px-2.5 gap-1.5 rounded-xl cursor-pointer ${
                  sharded ? "text-primary font-bold bg-primary/10" : "text-muted-foreground hover:text-primary"
                }`}
              >
                <SoulShardIcon filled={sharded} className="w-4 h-4" />
                <span className="text-xs font-semibold">{shardsCount.toLocaleString()}</span>
              </Button>

              <Button
                variant="ghost"
                size="sm"
                onClick={handleCopy}
                aria-label="Share post link"
                className="h-8 px-2.5 gap-1.5 text-muted-foreground hover:text-foreground rounded-xl cursor-pointer"
              >
                {copiedLink ? <Check className="w-3.5 h-3.5 text-accent" /> : <Copy className="w-3.5 h-3.5" />}
                <span className="text-xs font-medium">{copiedLink ? "Copied" : "Share"}</span>
              </Button>
            </div>

            <div className="flex items-center gap-2.5">
              <div className="flex items-center gap-1 text-[11px] text-muted-foreground font-medium">
                <Eye className="w-3.5 h-3.5 text-accent" />
                <span>{post.viewsCount} views</span>
              </div>
              <Button
                variant="ghost"
                size="icon"
                onClick={() => setIsBookmarked(!isBookmarked)}
                aria-label={isBookmarked ? "Remove bookmark" : "Bookmark post"}
                aria-pressed={isBookmarked}
                className={`w-8 h-8 rounded-lg cursor-pointer ${
                  isBookmarked ? "text-primary" : "text-muted-foreground hover:text-foreground"
                }`}
              >
                <Bookmark className={`w-4 h-4 ${isBookmarked ? "fill-primary" : ""}`} />
              </Button>
            </div>
          </div>

        </div>
      </DialogContent>
    </Dialog>
  );
}
