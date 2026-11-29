"use client";

import { useEffect, useRef } from "react";
import { ArrowLeft, Grid3X3 } from "lucide-react";
import { Button } from "@/components/ui/button";
import { FeedPostCard } from "@/features/feed/components/FeedPostCard";
import { PostItem } from "@/features/feed/model/feed-types";

interface ProfileFeedViewProps {
  posts: PostItem[];
  initialPostId: string;
  onBackToGrid: () => void;
  username: string;
}

export function ProfileFeedView({
  posts,
  initialPostId,
  onBackToGrid,
  username,
}: ProfileFeedViewProps) {
  const containerRef = useRef<HTMLDivElement>(null);
  const targetRef = useRef<HTMLDivElement>(null);

  // Scroll directly to clicked post on mount
  useEffect(() => {
    if (targetRef.current) {
      targetRef.current.scrollIntoView({ behavior: "instant", block: "start" });
    }
  }, [initialPostId]);

  return (
    <div ref={containerRef} className="w-full flex flex-col gap-4 animate-in fade-in-50 duration-200">
      {/* Sticky Top Header bar with Back Arrow & Grid Shortcut */}
      <div className="sticky top-0 z-30 -mx-3 sm:-mx-6 lg:-mx-8 px-4 py-3 bg-background/95 backdrop-blur-md border-b border-border/50 flex items-center justify-between">
        <div className="flex items-center gap-3">
          <Button
            type="button"
            variant="ghost"
            size="icon"
            onClick={onBackToGrid}
            aria-label="Back to grid"
            className="w-9 h-9 rounded-full bg-secondary/80 hover:bg-secondary text-foreground flex items-center justify-center cursor-pointer"
          >
            <ArrowLeft className="w-5 h-5" />
          </Button>

          <div className="flex flex-col">
            <span className="text-[10px] font-semibold text-muted-foreground uppercase tracking-wider">
              {username}&apos;s
            </span>
            <span className="font-heading font-black text-sm text-foreground">
              Posts Feed
            </span>
          </div>
        </div>

        <Button
          type="button"
          variant="outline"
          size="sm"
          onClick={onBackToGrid}
          className="h-8 gap-1.5 text-xs font-semibold rounded-full border-border/80 bg-secondary/60 hover:bg-secondary text-foreground cursor-pointer"
        >
          <Grid3X3 className="w-3.5 h-3.5" />
          <span>Grid</span>
        </Button>
      </div>

      {/* Vertical Continuous Post Stream */}
      <div className="flex flex-col gap-5 sm:gap-6 max-w-[680px] w-full mx-auto">
        {posts.map((post) => {
          const isTarget = post.id === initialPostId;
          return (
            <div
              key={post.id}
              ref={isTarget ? targetRef : undefined}
              className="scroll-mt-16 w-full"
            >
              <FeedPostCard post={post} />
            </div>
          );
        })}
      </div>
    </div>
  );
}
