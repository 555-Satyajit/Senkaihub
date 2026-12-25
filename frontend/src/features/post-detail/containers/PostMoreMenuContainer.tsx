"use client";

import { useRef, useState } from "react";
import { Flag, MoreHorizontal } from "lucide-react";
import { Button } from "@/components/ui/button";
import {
  DropdownMenu,
  DropdownMenuContent,
  DropdownMenuItem,
  DropdownMenuTrigger,
} from "@/components/ui/dropdown-menu";
import { useCurrentUser } from "@/features/auth";
import { ReportPostDialogContainer, canReportPost } from "@/features/report";

interface PostMoreMenuContainerProps {
  postId: string;
  authorUsername: string;
}

/** The post page's menu. Report is its only item, so it's hidden when the viewer can't report. */
export function PostMoreMenuContainer({ postId, authorUsername }: PostMoreMenuContainerProps) {
  const { user } = useCurrentUser();
  const triggerRef = useRef<HTMLButtonElement>(null);
  const [isReportOpen, setIsReportOpen] = useState(false);

  if (!canReportPost(user?.username, authorUsername)) return null;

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
          <DropdownMenuItem variant="destructive" onClick={() => setIsReportOpen(true)}>
            <Flag aria-hidden="true" />
            Report post
          </DropdownMenuItem>
        </DropdownMenuContent>
      </DropdownMenu>
      <ReportPostDialogContainer
        postId={postId}
        open={isReportOpen}
        onOpenChange={setIsReportOpen}
        returnFocusRef={triggerRef}
      />
    </>
  );
}
