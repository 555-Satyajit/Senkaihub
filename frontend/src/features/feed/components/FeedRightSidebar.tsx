"use client";

import Link from "next/link";
import { ShieldCheck, Trophy } from "lucide-react";
import { useCurrentUser } from "@/features/auth";
import { useProfile } from "@/features/profile";
import { Avatar, AvatarFallback, AvatarImage } from "@/components/ui/avatar";
import { Button } from "@/components/ui/button";
import { SoulShardIcon } from "@/components/icons/soul-shard-icon";

const suggestedCreators = [
  {
    name: "Faraz Tariq",
    status: "Super Active",
    avatar: "https://images.unsplash.com/photo-1507003211169-0a1dd7228f2d?w=100&auto=format&fit=crop&q=80",
    verified: true,
  },
  {
    name: "Tina Tzoo",
    status: "Cosplay Master",
    avatar: "https://images.unsplash.com/photo-1494790108377-be9c29b29330?w=100&auto=format&fit=crop&q=80",
    verified: true,
  },
  {
    name: "MKBHD Anime",
    status: "Top Reviewer",
    avatar: "https://images.unsplash.com/photo-1500648767791-00dcc994a43e?w=100&auto=format&fit=crop&q=80",
    verified: false,
  },
];

export function FeedRightSidebar() {
  const { user: me } = useCurrentUser();
  const { data: profile } = useProfile(me?.username);
  const displayName = profile?.display_name || me?.username || "Guest";
  const avatarSrc = profile?.avatar_url || me?.avatar_url || undefined;
  const initials = (me?.username || "SH").slice(0, 2).toUpperCase();

  return (
    <div className="flex w-full flex-col divide-y divide-border/50 border-l border-border/40 pl-6">
      {/* 1. Compact Profile Summary */}
      <section className="flex flex-col gap-4 pb-6">
        <Link href="/profile" className="group flex items-center gap-3.5">
          <Avatar className="size-12 rounded-[12px] ring-1 ring-border/60">
            <AvatarImage src={avatarSrc} alt={displayName} />
            <AvatarFallback className="rounded-[12px] bg-secondary font-black text-foreground">
              {initials}
            </AvatarFallback>
          </Avatar>
          <div className="min-w-0 flex-1">
            <div className="flex items-center gap-1.5">
              <h3 className="truncate font-heading text-sm font-bold text-foreground group-hover:underline">
                {displayName}
              </h3>
              <ShieldCheck aria-hidden="true" className="size-4 shrink-0 text-accent" />
            </div>
            <p className="truncate text-xs text-muted-foreground">@{me?.username || "guest"}</p>
          </div>
        </Link>

        <div className="flex items-center gap-5 text-xs tabular-nums">
          <span>
            <strong className="font-heading text-sm font-black text-foreground">
              {profile?.followers_count ?? 0}
            </strong>{" "}
            <span className="text-muted-foreground">Followers</span>
          </span>
          <span>
            <strong className="font-heading text-sm font-black text-foreground">
              {profile?.following_count ?? 0}
            </strong>{" "}
            <span className="text-muted-foreground">Following</span>
          </span>
        </div>

        <div className="flex items-center justify-between gap-3 pt-1">
          <div className="flex min-w-0 items-center gap-2.5">
            <SoulShardIcon filled className="size-5 shrink-0 text-primary" />
            <div className="min-w-0">
              <span className="font-heading text-base font-black text-foreground tabular-nums">
                {(profile?.shards_earned ?? 0).toLocaleString()}
              </span>
              <span className="ml-1.5 text-xs text-muted-foreground">Soul Shards</span>
            </div>
          </div>

          <span className="inline-flex shrink-0 items-center gap-1 text-xs font-semibold text-accent">
            <Trophy aria-hidden="true" className="size-3.5" />
            Tier 3
          </span>
        </div>
      </section>

      {/* 2. Suggested Creators */}
      <section className="flex flex-col gap-3 py-6">
        <div className="flex items-center justify-between">
          <h4 className="font-heading text-xs font-semibold tracking-wider text-muted-foreground uppercase">
            Suggested for you
          </h4>
          <Button
            variant="link"
            nativeButton={false}
            render={<Link href="/search" />}
            className="h-auto p-0 text-xs font-semibold text-muted-foreground hover:text-primary"
          >
            See all
          </Button>
        </div>

        <div className="flex flex-col divide-y divide-border/30">
          {suggestedCreators.map((creator) => (
            <div key={creator.name} className="flex items-center justify-between gap-2.5 py-2.5 first:pt-1 last:pb-0">
              <div className="flex min-w-0 items-center gap-2.5">
                <Avatar className="size-9 shrink-0 rounded-[10px] ring-1 ring-border/50">
                  <AvatarImage src={creator.avatar} alt={creator.name} />
                  <AvatarFallback className="rounded-[10px] text-xs">{creator.name[0]}</AvatarFallback>
                </Avatar>
                <div className="min-w-0">
                  <div className="flex items-center gap-1">
                    <p className="truncate text-xs font-semibold text-foreground">{creator.name}</p>
                    {creator.verified && (
                      <ShieldCheck aria-hidden="true" className="size-3 shrink-0 text-accent" />
                    )}
                  </div>
                  <p className="truncate text-[11px] text-muted-foreground">{creator.status}</p>
                </div>
              </div>
              <Button
                size="sm"
                style={{ background: "var(--gradient-btn)" }}
                className="h-7 shrink-0 rounded-[8px] border-0 px-3 text-[11px] font-semibold text-primary-foreground hover:brightness-110"
              >
                Follow
              </Button>
            </div>
          ))}
        </div>
      </section>
    </div>
  );
}
