import Link from "next/link";
import { EyeOff, Lock } from "lucide-react";
import type { PostClan } from "../model/feed-types";

interface PostClanLabelProps {
  clan?: PostClan | null;
  isMembersOnly?: boolean;
  /** A clan war entry before the results: only its artist and those who choose the lineup see it. */
  isSealed?: boolean;
  className?: string;
}

/** The clan a post is in and whether only its members see it. Nothing for an ordinary post. */
export function PostClanLabel({
  clan,
  isMembersOnly = false,
  isSealed = false,
  className = "",
}: PostClanLabelProps) {
  if (!clan && !isMembersOnly && !isSealed) return null;
  return (
    <span className={`inline-flex min-w-0 items-center gap-1.5 ${className}`}>
      {isMembersOnly && (
        <Lock role="img" aria-label="Members only" className="size-3 shrink-0 text-accent" />
      )}
      {isSealed && (
        <span className="inline-flex shrink-0 items-center gap-1 font-semibold text-accent">
          <EyeOff aria-hidden="true" className="size-3" />
          Hidden until the war&apos;s results
        </span>
      )}
      {clan && (
        <Link href={`/clan/${clan.slug}`} className="truncate hover:text-foreground hover:underline">
          [{clan.tag}] {clan.name}
        </Link>
      )}
    </span>
  );
}
