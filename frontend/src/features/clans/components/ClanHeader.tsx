import type { ReactNode } from "react";
import Image from "next/image";
import Link from "next/link";
import { Crown, Users } from "lucide-react";
import type { ClanDetails } from "../model/clan";
import { displayName, FOCUS_LABELS, memberCountLabel, roleTitle } from "../model/clan-labels";
import { ClanCrest } from "./ClanCrest";
import { ClanAwards, ClanSeasonPlace } from "./ClanSeason";

/** The top of a clan's page. `action` is the membership button. */
export function ClanHeader({ clan, action }: { clan: ClanDetails; action: ReactNode }) {
  return (
    <header className="flex flex-col">
      <div className="relative h-36 overflow-hidden rounded-lg bg-linear-to-br from-primary/30 via-secondary to-accent/20 sm:h-56">
        {clan.banner_url && (
          <Image src={clan.banner_url} alt="" fill preload sizes="100vw" className="object-cover" />
        )}
      </div>

      <div className="relative -mt-10 flex flex-col gap-3 px-3 sm:px-5">
        <div className="flex flex-wrap items-end justify-between gap-3">
          <ClanCrest
            clan={clan}
            size={96}
            preload
            className="size-20 border-4 border-background bg-secondary text-lg sm:size-24"
          />
          {action}
        </div>

        <div className="flex min-w-0 flex-col gap-1.5">
          <h1 className="font-heading text-2xl font-black tracking-tight break-words text-foreground sm:text-3xl">
            {clan.name}{" "}
            <span className="text-base font-semibold text-muted-foreground">[{clan.tag}]</span>
          </h1>
          {clan.motto && <p className="text-sm break-words text-muted-foreground">{clan.motto}</p>}
          <div className="flex flex-wrap items-center gap-x-4 gap-y-1 text-sm text-muted-foreground">
            {clan.leader && (
              <span className="flex min-w-0 items-center gap-1.5">
                <Crown aria-hidden="true" className="size-4 shrink-0 text-accent" />
                <span className="min-w-0">
                  {roleTitle("leader", clan.role_titles)}:{" "}
                  <Link
                    href={`/profile/${clan.leader.username}`}
                    className="font-medium text-foreground hover:underline"
                  >
                    {displayName(clan.leader)}
                  </Link>
                </span>
              </span>
            )}
            <span className="flex items-center gap-1.5">
              <Users aria-hidden="true" className="size-4" />
              {memberCountLabel(clan)}
            </span>
            <span>{FOCUS_LABELS[clan.focus]}</span>
            <ClanSeasonPlace clan={clan} />
          </div>
          <ClanAwards awards={clan.awards} />
        </div>
      </div>
    </header>
  );
}
