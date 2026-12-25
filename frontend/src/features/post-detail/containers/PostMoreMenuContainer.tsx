"use client";

import { useRef, useState } from "react";
import { BadgeCheck, Flag, MoreHorizontal } from "lucide-react";
import { Button } from "@/components/ui/button";
import {
  DropdownMenu,
  DropdownMenuContent,
  DropdownMenuItem,
  DropdownMenuTrigger,
} from "@/components/ui/dropdown-menu";
import { useCurrentUser } from "@/features/auth";
import type { PostItem } from "@/features/feed";
import { ReportPostDialogContainer, canReportPost } from "@/features/report";
import { VerifyOcDialogContainer, canVerifyPost } from "@/features/verified-oc";

interface PostMoreMenuContainerProps {
  post: PostItem;
}

/** The post page's menu: verify your own work, or report someone else's. Hidden when it'd be empty. */
export function PostMoreMenuContainer({ post }: PostMoreMenuContainerProps) {
  const { user } = useCurrentUser();
  const triggerRef = useRef<HTMLButtonElement>(null);
  const [isReportOpen, setIsReportOpen] = useState(false);
  const [isVerifyOpen, setIsVerifyOpen] = useState(false);
  const canReport = canReportPost(user?.username, post.author.username);
  const canVerify = canVerifyPost(user?.username, post);

  if (!canReport && !canVerify) return null;

  return (
    <>
      <DropdownMenu>
        <DropdownMenuTrigger
          ref={triggerRef}
          render={<Button variant="ghost" size="icon" aria-label="More options for this post" />}
        >
          <MoreHorizontal aria-hidden="true" />
        </DropdownMenuTrigger>
        <DropdownMenuContent align="end" className="w-44">
          {canVerify && (
            <DropdownMenuItem onClick={() => setIsVerifyOpen(true)}>
              <BadgeCheck aria-hidden="true" />
              Verify as OC
            </DropdownMenuItem>
          )}
          {canReport && (
            <DropdownMenuItem variant="destructive" onClick={() => setIsReportOpen(true)}>
              <Flag aria-hidden="true" />
              Report post
            </DropdownMenuItem>
          )}
        </DropdownMenuContent>
      </DropdownMenu>
      {canVerify && (
        <VerifyOcDialogContainer
          postId={post.id}
          open={isVerifyOpen}
          onOpenChange={setIsVerifyOpen}
          returnFocusRef={triggerRef}
        />
      )}
      {canReport && (
        <ReportPostDialogContainer
          postId={post.id}
          open={isReportOpen}
          onOpenChange={setIsReportOpen}
          returnFocusRef={triggerRef}
        />
      )}
    </>
  );
}
