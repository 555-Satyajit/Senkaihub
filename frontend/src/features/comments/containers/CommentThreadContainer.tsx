"use client";

import { useRef, useState } from "react";
import { toast } from "@/components/ui/toast";
import { ReportCommentDialogContainer } from "@/features/report";
import { useCommentThread } from "../hooks/useCommentThread";
import { useCurrentUser } from "@/features/auth";
import { CommentItemCard } from "../components/CommentItemCard";
import { CommentInputBar } from "../components/CommentInputBar";
import { Menu } from "lucide-react";
import { Button } from "@/components/ui/button";
import { Skeleton } from "@/components/ui/skeleton";

interface CommentThreadContainerProps {
  postId: string;
  postOwnerUsername?: string;
  currentUsername?: string;
}

export function CommentThreadContainer({
  postId,
  postOwnerUsername = "",
  currentUsername,
}: CommentThreadContainerProps) {
  const { user } = useCurrentUser();
  const resolvedUsername = currentUsername ?? user?.username ?? "";
  const {
    comments,
    loadedCount,
    handleVote,
    addComment,
    editComment,
    deleteComment,
    togglePinComment,
    isLoading,
    error,
    retry,
    hasMore,
    isLoadingMore,
    loadMoreError,
    loadMore,
  } = useCommentThread(postId);

  const reportedFrom = useRef<HTMLElement | null>(null);
  const [reportedId, setReportedId] = useState<number | null>(null);
  const [isReporting, setIsReporting] = useState(false);

  const report = (commentId: string, menuButton: HTMLElement | null) => {
    if (!resolvedUsername) {
      toast.add({ type: "error", title: "Sign in to report a comment." });
      return;
    }
    reportedFrom.current = menuButton;
    setReportedId(Number(commentId));
    setIsReporting(true);
  };

  return (
    <div className="flex flex-col gap-5 w-full">
      {/* 1. YouTube Header: "X Comments   ☰ Sort by" */}
      <div className="flex items-center gap-6 pt-2">
        <h2 className="font-heading font-bold text-lg sm:text-xl text-foreground tracking-tight">
          {loadedCount.toLocaleString()}
          {hasMore ? "+" : ""} Comments
        </h2>

        <Button
          variant="ghost"
          size="sm"
          className="h-8 gap-2 text-xs sm:text-sm font-semibold text-foreground hover:bg-secondary/60 rounded-lg px-2.5"
        >
          <Menu className="w-4 h-4" />
          <span>Sort by</span>
        </Button>
      </div>

      {/* 2. Top-level YouTube Comment Input */}
      <div className="pb-1">
        <CommentInputBar
          postId={postId}
          onSubmitComment={addComment}
        />
      </div>

      {/* 3. YouTube-Style Stream of Comments */}
      <div className="flex flex-col gap-4 sm:gap-5 pt-1" aria-busy={isLoading}>
        {isLoading ? (
          <div className="flex flex-col gap-4" aria-label="Loading comments">
            {[0, 1, 2].map((i) => (
              <div key={i} className="flex items-start gap-3">
                <Skeleton className="w-9 h-9 rounded-full" />
                <div className="flex-1 flex flex-col gap-2">
                  <Skeleton className="h-3 w-32" />
                  <Skeleton className="h-3 w-full" />
                </div>
              </div>
            ))}
          </div>
        ) : error ? (
          <div role="alert" className="py-10 flex flex-col items-center gap-3 text-center">
            <p className="text-xs sm:text-sm text-muted-foreground">Couldn&apos;t load comments. {error}</p>
            <Button variant="outline" size="sm" onClick={retry} className="rounded-full text-xs">
              Try again
            </Button>
          </div>
        ) : comments.length === 0 ? (
          <div className="py-12 text-center text-muted-foreground text-xs sm:text-sm">
            No comments yet. Be the first to start the conversation!
          </div>
        ) : (
          comments.map((comment) => (
            <CommentItemCard
              key={comment.id}
              comment={comment}
              depth={0}
              currentUsername={resolvedUsername}
              postOwnerUsername={postOwnerUsername}
              onVote={handleVote}
              onAddComment={addComment}
              onEditComment={editComment}
              onDeleteComment={deleteComment}
              onTogglePin={togglePinComment}
              onReport={report}
            />
          ))
        )}

        {!isLoading && !error && (hasMore || loadMoreError) && (
          <div className="flex flex-col items-center gap-2 pt-1">
            {loadMoreError && (
              <p role="alert" className="text-xs text-destructive">
                {loadMoreError}
              </p>
            )}
            <Button
              variant="ghost"
              size="sm"
              onClick={loadMore}
              disabled={isLoadingMore}
              className="rounded-full text-xs font-semibold text-primary hover:bg-primary/10"
            >
              {isLoadingMore ? "Loading…" : loadMoreError ? "Try again" : "Load more comments"}
            </Button>
          </div>
        )}
      </div>

      {reportedId !== null && (
        <ReportCommentDialogContainer
          commentId={reportedId}
          open={isReporting}
          onOpenChange={setIsReporting}
          returnFocusRef={reportedFrom}
        />
      )}
    </div>
  );
}
