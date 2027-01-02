"use client";

import { SettingsCard } from "@/components/settings/settings-card";
import { Button } from "@/components/ui/button";
import { toast } from "@/components/ui/toast";
import { ClanListSkeleton, ClanMessage } from "@/features/clans";
import {
  privacyErrorMessage,
  useDataExport,
  useDownloadExport,
  useRequestExport,
} from "@/features/privacy";
import { dataExportView } from "../model/data-export";

const showError = (error: unknown) =>
  void toast.add({ type: "error", title: privacyErrorMessage(error) });

/** "Download my data" on the settings page. */
export function DataExportContainer() {
  const latest = useDataExport();
  const request = useRequestExport();
  const download = useDownloadExport();

  if (latest.isPending) return <ClanListSkeleton label="Loading your download" />;
  if (latest.data === undefined) {
    return (
      <ClanMessage
        title="We couldn't load your download"
        text={privacyErrorMessage(latest.error)}
        onRetry={() => void latest.refetch()}
      />
    );
  }
  // Read when it was fetched: rendering must not depend on the clock.
  const { status, downloadId, canRequest, wait } = dataExportView(
    latest.data,
    new Date(latest.dataUpdatedAt),
  );
  return (
    <SettingsCard title="A copy of your data">
      <p className="px-3.5 py-3 text-sm leading-relaxed text-muted-foreground">
        One ZIP file with your account, posts, comments, messages, follows, saved posts, progress
        and settings, and the images you uploaded.
      </p>
      <div className="flex flex-col items-start gap-3 px-3.5 py-3">
        <p role="status" className="text-sm leading-relaxed">
          {status}
        </p>
        {downloadId && (
          <Button
            type="button"
            disabled={download.isPending}
            onClick={() => download.mutate(downloadId, { onError: showError })}
          >
            Download
          </Button>
        )}
        {canRequest && (
          <Button
            type="button"
            variant={downloadId ? "outline" : "default"}
            disabled={request.isPending}
            onClick={() => request.mutate(undefined, { onError: showError })}
          >
            {downloadId ? "Ask for a new one" : "Ask for my data"}
          </Button>
        )}
        {wait && <p className="text-xs text-muted-foreground">{wait}</p>}
      </div>
    </SettingsCard>
  );
}
