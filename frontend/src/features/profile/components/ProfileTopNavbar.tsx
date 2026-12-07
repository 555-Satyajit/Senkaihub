"use client";

import { useState } from "react";
import { Share2, Check, MoreHorizontal } from "lucide-react";
import { useCurrentUser } from "@/features/auth/hooks/use-current-user";
import { Button } from "@/components/ui/button";

interface ProfileTopNavbarProps {
  name: string;
  handle: string;
}

export function ProfileTopNavbar({ name, handle }: ProfileTopNavbarProps) {
  const [copied, setCopied] = useState(false);
  const { user: me } = useCurrentUser();
  const displayHandle = handle && handle !== "@altersky" ? handle : me?.username ? `@${me.username}` : handle;
  const displayName = name && name !== "ALTERSKY" ? name : me?.username || name;

  const handleShare = async () => {
    const cleanHandle = displayHandle.replace(/^@/, "");
    const url = cleanHandle
      ? `${window.location.origin}/profile/${encodeURIComponent(cleanHandle)}`
      : window.location.href;

    if (navigator.share) {
      try {
        await navigator.share({ title: `${displayName || cleanHandle} on SenkaiHub`, url });
        return;
      } catch {
        // Fallback to clipboard if user cancels or share fails
      }
    }
    try {
      await navigator.clipboard.writeText(url);
      setCopied(true);
      setTimeout(() => setCopied(false), 2000);
    } catch {
      // Clipboard unavailable
    }
  };

  return (
    <header className="h-[64px] md:h-[76px] bg-background/90 backdrop-blur-md px-4 sm:px-6 md:px-8 flex items-center justify-between sticky top-0 z-30 border-b border-border/40">
      {/* Left: Profile Name & Handle */}
      <div className="flex items-center gap-3.5">
        <div>
          <h1 className="font-heading font-bold text-base md:text-lg text-foreground leading-tight">
            {displayName}
          </h1>
          <span className="text-xs text-muted-foreground font-medium">
            {displayHandle}
          </span>
        </div>
      </div>

      {/* Right: Share + More Actions */}
      <div className="flex items-center gap-2.5">
        <Button
          variant="outline"
          size="sm"
          onClick={handleShare}
          aria-label="Share Profile"
          className="rounded-xl border-border/70 bg-card hover:bg-secondary text-foreground text-xs font-semibold gap-1.5 h-9 px-3.5 shadow-sm cursor-pointer"
        >
          {copied ? (
            <Check className="w-3.5 h-3.5 text-emerald-400" />
          ) : (
            <Share2 className="w-3.5 h-3.5 text-muted-foreground" />
          )}
          <span className="hidden sm:inline">{copied ? "Copied!" : "Share Profile"}</span>
        </Button>

        <Button
          variant="ghost"
          size="icon"
          aria-label="More options"
          className="w-9 h-9 rounded-xl bg-card hover:bg-secondary text-muted-foreground border border-border/60"
        >
          <MoreHorizontal className="w-4 h-4" />
        </Button>
      </div>
    </header>
  );
}
