import Link from "next/link";
import { Image as ImageIcon, Plus } from "lucide-react";
import { Button } from "@/components/ui/button";

/** Compact dark crimson-accented composer bar at the top of the desktop feed. */
export function HeroBannerCard() {
  return (
    <div className="flex flex-col gap-3 border-b border-border/50 pb-5">
      <div className="flex flex-wrap items-center justify-between gap-2">
        <div className="flex items-center gap-2">
          <span
            aria-hidden="true"
            className="size-2 shrink-0 rounded-full bg-primary"
          />
          <span className="font-heading text-xs font-semibold tracking-wider text-muted-foreground uppercase">
            Share something new
          </span>
        </div>
        <Link
          href="/wars"
          className="text-xs font-medium text-accent hover:underline"
        >
          Clan wars
        </Link>
      </div>

      <div className="flex items-center gap-3 rounded-[14px] border border-border/50 bg-secondary/40 p-2 pl-4 transition-colors hover:border-border/80">
        <Link
          href="/create-post"
          className="min-w-0 flex-1 truncate text-sm text-muted-foreground hover:text-foreground"
        >
          Post fan art, cosplay, clips, or theories…
        </Link>
        <div className="flex shrink-0 items-center gap-2">
          <Button
            variant="ghost"
            size="icon"
            nativeButton={false}
            render={<Link href="/create-post" aria-label="Add image" />}
            className="size-9 rounded-[10px] text-muted-foreground hover:bg-secondary hover:text-foreground"
          >
            <ImageIcon aria-hidden="true" className="size-4" />
          </Button>
          <Button
            size="sm"
            nativeButton={false}
            render={<Link href="/create-post" />}
            style={{ background: "var(--gradient-btn)" }}
            className="h-9 rounded-[10px] border-0 px-4 text-xs font-semibold text-primary-foreground shadow-sm hover:brightness-110"
          >
            <Plus aria-hidden="true" className="size-4" />
            Create post
          </Button>
        </div>
      </div>
    </div>
  );
}
