"use client";

import { useEffect, useMemo, useState, type ReactNode } from "react";
import Link from "next/link";
import { Search } from "lucide-react";
import { Avatar, AvatarFallback, AvatarImage } from "@/components/ui/avatar";
import { Input } from "@/components/ui/input";
import { Tabs, TabsList, TabsTrigger } from "@/components/ui/tabs";
import type { ClanMember, ClanRole, RoleTitles } from "../model/clan";
import { CLAN_ROLES, clanDate, displayName, roleTitle } from "../model/clan-labels";
import { muteEnd } from "../model/mute";

interface ClanMemberListProps {
  members: ClanMember[];
  maxMembers?: number;
  titles: RoleTitles;
  renderActions: (member: ClanMember) => ReactNode;
}

type MemberFilter = "all" | "leaders";

const LEADERSHIP_ROLES = new Set<ClanRole>(["leader", "co_leader", "officer"]);

function roleOrder(role: ClanRole): number {
  const index = CLAN_ROLES.indexOf(role);
  return index === -1 ? CLAN_ROLES.length : index;
}

/** Searchable, role-filterable borderless clan member directory with debounced search. */
export function ClanMemberList({
  members,
  maxMembers,
  titles,
  renderActions,
}: ClanMemberListProps) {
  const [query, setQuery] = useState("");
  const [debouncedQuery, setDebouncedQuery] = useState("");
  const [filter, setFilter] = useState<MemberFilter>("all");

  useEffect(() => {
    const timer = setTimeout(() => setDebouncedQuery(query), 200);
    return () => clearTimeout(timer);
  }, [query]);

  const sorted = useMemo(
    () => [...members].sort((a, b) => roleOrder(a.role) - roleOrder(b.role)),
    [members],
  );
  const leaderCount = useMemo(
    () => sorted.filter((member) => LEADERSHIP_ROLES.has(member.role)).length,
    [sorted],
  );

  const visible = useMemo(() => {
    const needle = debouncedQuery.trim().toLowerCase();
    return sorted.filter((member) => {
      if (filter === "leaders" && !LEADERSHIP_ROLES.has(member.role)) return false;
      if (!needle) return true;
      const label = roleTitle(member.role, titles).toLowerCase();
      return (
        displayName(member).toLowerCase().includes(needle) ||
        member.username.toLowerCase().includes(needle) ||
        label.includes(needle)
      );
    });
  }, [sorted, filter, debouncedQuery, titles]);

  const countLabel = maxMembers ? `${members.length} / ${maxMembers}` : `${members.length}`;

  return (
    <section aria-labelledby="clan-members-heading" className="mx-auto flex w-full max-w-3xl flex-col gap-4 pt-1">
      <div className="flex flex-col gap-3">
        <div className="flex items-baseline justify-between gap-2">
          <h2
            id="clan-members-heading"
            className="font-heading text-xl font-black tracking-tight text-foreground"
          >
            Members
          </h2>
          <span className="text-xs font-medium text-muted-foreground tabular-nums">
            {countLabel}
          </span>
        </div>

        <div className="relative">
          <Input
            type="search"
            value={query}
            onChange={(event) => setQuery(event.target.value)}
            placeholder="Search members"
            aria-label="Search members"
            className="h-10 rounded-[12px] border-border/50 bg-secondary/50 pr-10 pl-3.5 text-sm hover:bg-secondary/70 focus-visible:bg-secondary"
          />
          <Search
            aria-hidden="true"
            className="pointer-events-none absolute top-1/2 right-3.5 size-4 -translate-y-1/2 text-muted-foreground"
          />
        </div>

        <Tabs
          value={filter}
          onValueChange={(next) => setFilter(next as MemberFilter)}
          className="border-b border-border/50"
        >
          <TabsList variant="line" aria-label="Filter members" className="h-9 gap-4 p-0">
            <TabsTrigger
              value="all"
              className="flex-none rounded-none px-1 pb-2 text-xs font-semibold after:bottom-0 after:h-0 after:border-b-2 after:border-primary after:bg-transparent data-active:text-foreground"
            >
              All ({members.length})
            </TabsTrigger>
            <TabsTrigger
              value="leaders"
              className="flex-none rounded-none px-1 pb-2 text-xs font-semibold after:bottom-0 after:h-0 after:border-b-2 after:border-primary after:bg-transparent data-active:text-foreground"
            >
              Leadership ({leaderCount})
            </TabsTrigger>
          </TabsList>
        </Tabs>
      </div>

      {visible.length === 0 ? (
        <p className="py-10 text-center text-sm text-muted-foreground">No matching members</p>
      ) : (
        <ul className="divide-y divide-border/40">
          {visible.map((member) => {
            const name = displayName(member);
            const showHandle = name.toLowerCase() !== member.username.toLowerCase();
            const label = roleTitle(member.role, titles);
            const isLeader = member.role === "leader";
            const isStaff = LEADERSHIP_ROLES.has(member.role) && !isLeader;
            const actions = renderActions(member);

            return (
              <li
                key={member.username}
                className="flex items-center gap-3 px-1 py-3 transition-colors hover:bg-secondary/25"
              >
                <Link
                  href={`/profile/${member.username}`}
                  aria-label={`View ${name}'s profile`}
                  className="shrink-0"
                >
                  <Avatar size="lg" className="size-10 ring-1 ring-border/70">
                    <AvatarImage src={member.avatar_url} alt="" />
                    <AvatarFallback className="text-sm font-bold">
                      {name.slice(0, 1).toUpperCase()}
                    </AvatarFallback>
                  </Avatar>
                </Link>

                <div className="min-w-0 flex-1">
                  <div className="flex min-w-0 items-baseline gap-1.5">
                    <Link
                      href={`/profile/${member.username}`}
                      className="truncate font-heading text-sm font-semibold text-foreground hover:underline"
                    >
                      {name}
                    </Link>
                    {showHandle && (
                      <span className="truncate text-xs text-muted-foreground">
                        @{member.username}
                      </span>
                    )}
                  </div>
                  <p className="mt-0.5 truncate text-xs text-muted-foreground">
                    Joined {clanDate(member.joined_at)}
                    {member.muted_until && (
                      <span className="text-accent"> · Muted until {muteEnd(member.muted_until)}</span>
                    )}
                  </p>
                </div>

                <div className="flex shrink-0 items-center gap-2">
                  <span
                    style={isLeader ? { background: "var(--gradient-btn)" } : undefined}
                    className={
                      isLeader
                        ? "inline-flex h-6 shrink-0 items-center justify-center rounded-[6px] px-2.5 text-[11px] font-semibold whitespace-nowrap text-primary-foreground"
                        : isStaff
                          ? "inline-flex h-6 shrink-0 items-center justify-center rounded-[6px] bg-secondary px-2.5 text-[11px] font-semibold whitespace-nowrap text-foreground"
                          : "text-[11px] font-medium whitespace-nowrap text-muted-foreground"
                    }
                  >
                    {label}
                  </span>
                  {actions}
                </div>
              </li>
            );
          })}
        </ul>
      )}
    </section>
  );
}
