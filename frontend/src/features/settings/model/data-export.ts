import type { DataExport } from "@/features/privacy";

const DAY = new Intl.DateTimeFormat("en", { dateStyle: "medium" });
const TIME = new Intl.DateTimeFormat("en", { dateStyle: "medium", timeStyle: "short" });

/** What the settings page says about the newest copy, and what can be done. */
export function dataExportView(latest: DataExport | null, now: Date) {
  const nextAt = latest?.next_request_at ? new Date(latest.next_request_at) : null;
  const mustWait = nextAt !== null && nextAt > now;
  return {
    status: statusText(latest),
    downloadId: latest?.file?.id ?? null,
    canRequest: latest?.status !== "pending" && !mustWait,
    /** Why asking isn't possible yet. */
    wait: mustWait ? `You can ask for a new one from ${TIME.format(nextAt)}.` : null,
  };
}

function statusText(latest: DataExport | null): string {
  const file = latest?.file;
  const size = file && fileSize(file.size);
  const until = file && DAY.format(new Date(file.expires_at));
  const earlier = file ? ` You can still download your earlier file (${size}) until ${until}.` : "";
  switch (latest?.status) {
    case "pending":
      return `We're preparing your file. The bell tells you when it's ready, so you can leave this page.${earlier}`;
    case "ready":
      return `Your file is ready (${size}). You can download it until ${until}.`;
    case "failed":
      return `We couldn't prepare your file. Please ask for it again.${earlier}`;
    default:
      return "We put it together in the background, and the bell tells you when it's ready.";
  }
}

function fileSize(bytes: number): string {
  const mb = bytes / (1024 * 1024);
  return mb >= 1 ? `${mb.toFixed(1)} MB` : `${Math.max(1, Math.round(bytes / 1024))} KB`;
}
