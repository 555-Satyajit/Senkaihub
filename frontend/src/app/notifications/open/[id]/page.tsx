import type { Metadata } from "next";
import { redirect } from "next/navigation";
import { OpenNotificationContainer } from "@/features/notifications";

export const metadata: Metadata = { title: "Notifications | SenkaiHub" };

interface OpenNotificationPageProps {
  params: Promise<{ id: string }>;
}

/** Only passed through, on the way from a popup to its page. */
export default async function OpenNotificationPage({ params }: OpenNotificationPageProps) {
  const id = Number((await params).id);
  if (!Number.isSafeInteger(id) || id < 1) redirect("/notifications");

  return (
    <main className="min-h-screen bg-background px-4 py-3 text-foreground sm:px-6 lg:px-8">
      <OpenNotificationContainer id={id} />
    </main>
  );
}
