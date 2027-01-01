"use client";

import { useEffect } from "react";
import Link from "next/link";
import { useRouter } from "next/navigation";
import { Button } from "@/components/ui/button";
import { loginPath, useCurrentUser } from "@/features/auth";
import { NotificationListSkeleton } from "../components/NotificationListSkeleton";
import { NotificationMessage } from "../components/NotificationMessage";
import { useNotification } from "../hooks/use-notifications";
import { notificationView } from "../model/notification-view";

/**
 * Goes on to what a notification is about, or to the list when that is gone. A popup that hides
 * its details links here, because the real address can have a name in it.
 */
export function OpenNotificationContainer({ id }: { id: number }) {
  const router = useRouter();
  const { user, isLoading, isError: isUserError, refetch } = useCurrentUser();
  const { notification, isError, retry } = useNotification(id);
  const href =
    notification === undefined
      ? null
      : ((notification && notificationView(notification).href) ?? "/notifications");

  useEffect(() => {
    // Replaced, so that going back doesn't lead here again.
    if (href) router.replace(href);
  }, [href, router]);

  if (!isLoading && !user && isUserError) {
    return <NotificationMessage title="We couldn't load your account" onRetry={() => void refetch()} />;
  }
  if (!isLoading && !user) {
    return (
      <NotificationMessage
        title="Log in to see your notifications."
        action={
          <Button
            nativeButton={false}
            render={<Link href={loginPath(`/notifications/open/${id}`)} />}
          >
            Log in
          </Button>
        }
      />
    );
  }
  if (isError) {
    return <NotificationMessage title="We couldn't load your notifications" onRetry={retry} />;
  }
  return <NotificationListSkeleton />;
}
