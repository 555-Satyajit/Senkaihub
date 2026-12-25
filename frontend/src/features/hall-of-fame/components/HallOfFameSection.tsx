"use client";

import { formatPeriodLabel } from "../model/apex-format";
import type { ApexPeriodType, HallOfFamePage } from "../model/apex-types";
import { splitPodium } from "../model/hof-entry";
import type { OnHofSharded } from "./HofEntryDetails";
import { HofMessage } from "./HofMessage";
import { HofPodium } from "./HofPodium";
import { HofRankList } from "./HofRankList";
import { HofSkeleton } from "./HofSkeleton";

interface HallOfFameSectionProps {
  periodType: ApexPeriodType;
  /** The period asked for; undefined for the latest. */
  periodKey: string | undefined;
  page: HallOfFamePage | undefined;
  isLoading: boolean;
  error: string | null;
  errorCode: string | null;
  onRetry: () => void;
  /** The newest earlier period with winners, if there is one. */
  previousKey: string | undefined;
  onPeriodChange: (periodKey: string | undefined) => void;
  onAllCategories: () => void;
  onSharded: OnHofSharded;
}

export function HallOfFameSection({
  periodType,
  periodKey,
  page,
  isLoading,
  error,
  errorCode,
  onRetry,
  previousKey,
  onPeriodChange,
  onAllCategories,
  onSharded,
}: HallOfFameSectionProps) {
  if (isLoading) {
    return (
      <>
        <p role="status" className="sr-only">
          Loading winners
        </p>
        <HofSkeleton />
      </>
    );
  }

  if (!page) {
    const asked = periodKey ? formatPeriodLabel(periodType, periodKey) : "That period";
    const seeLatest = { actionLabel: "See the latest", onAction: () => onPeriodChange(undefined) };
    if (errorCode === "period_not_closed") {
      return (
        <HofMessage title={`${asked} isn’t over yet`} {...seeLatest}>
          Winners are picked once the period has ended.
        </HofMessage>
      );
    }
    if (errorCode === "invalid_period_key") {
      return <HofMessage title={`${asked} doesn’t exist`} {...seeLatest} />;
    }
    if (errorCode === "unknown_scope") {
      return (
        <HofMessage
          title="That category doesn’t exist"
          actionLabel="Show all categories"
          onAction={onAllCategories}
        />
      );
    }
    return (
      <HofMessage isError title="Couldn’t load the Hall of Fame" actionLabel="Try again" onAction={onRetry}>
        {error}
      </HofMessage>
    );
  }

  const label = formatPeriodLabel(page.periodType, page.periodKey);
  if (page.entries.length === 0) {
    // The API doesn't say why there are no winners: they may still be in review.
    return (
      <HofMessage
        title={`No ${page.periodType} champion to show for ${label}`}
        actionLabel={previousKey && `See ${formatPeriodLabel(page.periodType, previousKey)}`}
        onAction={() => onPeriodChange(previousKey)}
      >
        Winners appear after a short review. A post needs at least 5 different people to shard it
        within the period.
      </HofMessage>
    );
  }

  const { podium, rest } = splitPodium(page.entries);
  return (
    <div className="flex flex-col gap-6">
      <h2 className="font-heading text-lg font-bold text-foreground">Winners of {label}</h2>
      {podium.length > 0 && <HofPodium entries={podium} onSharded={onSharded} />}
      {rest.length > 0 && <HofRankList entries={rest} onSharded={onSharded} />}
    </div>
  );
}
