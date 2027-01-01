"use client";

import { Button } from "@/components/ui/button";
import { ClanApplicationList } from "../components/ClanApplicationList";
import { ClanListSkeleton } from "../components/ClanListSkeleton";
import { ClanMessage } from "../components/ClanMessage";
import {
  runClanAction,
  useAnswerApplication,
  useClanApplications,
} from "../hooks/use-clan-actions";
import type { ClanApplication } from "../model/clan";
import { clanErrorMessage } from "../model/clan-errors";
import { displayName } from "../model/clan-labels";

export function ClanApplicationsContainer({ slug }: { slug: string }) {
  const query = useClanApplications(slug);
  const answer = useAnswerApplication(slug);

  if (query.isPending) return <ClanListSkeleton label="Loading applications" />;
  if (!query.data) {
    return (
      <ClanMessage
        title="We couldn't load the applications"
        text={clanErrorMessage(query.error)}
        onRetry={() => void query.refetch()}
      />
    );
  }

  const applications = query.data.pages.flatMap((page) => page.items);
  if (applications.length === 0 && !query.hasNextPage) {
    return <ClanMessage title="No applications" text="New ones show up here, oldest first." />;
  }

  const reply = ({ id, user }: ClanApplication, accept: boolean) =>
    void runClanAction(
      () => answer.mutateAsync({ id, accept }),
      accept ? `${displayName(user)} is now a member.` : `${displayName(user)} was turned down.`,
    );

  return (
    <div className="flex flex-col gap-4">
      <ClanApplicationList applications={applications} isBusy={answer.isPending} onAnswer={reply} />
      {query.isFetchNextPageError && (
        <p role="alert" className="text-center text-sm text-muted-foreground">
          {clanErrorMessage(query.error)}
        </p>
      )}
      {query.hasNextPage && (
        <Button
          type="button"
          variant="outline"
          className="self-center"
          disabled={query.isFetchingNextPage}
          onClick={() => void query.fetchNextPage()}
        >
          {query.isFetchingNextPage ? "Loading…" : "Load more"}
        </Button>
      )}
    </div>
  );
}
