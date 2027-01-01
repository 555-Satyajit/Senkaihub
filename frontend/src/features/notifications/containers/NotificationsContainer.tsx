"use client";

import { useState } from "react";
import Link from "next/link";
import { Check } from "lucide-react";
import { Button } from "@/components/ui/button";
import { Tabs, TabsList, TabsTrigger } from "@/components/ui/tabs";
import { toast } from "@/components/ui/toast";
import { loginPath, useCurrentUser } from "@/features/auth";
import { NotificationItem } from "../components/NotificationItem";
import { NotificationListSkeleton } from "../components/NotificationListSkeleton";
import { NotificationMessage } from "../components/NotificationMessage";
import { useMarkRead, useNotifications, useUnreadCount } from "../hooks/use-notifications";
import { NOTIFICATION_FILTERS, type NotificationFilter } from "../model/notification";
import { PushControlContainer } from "./PushControlContainer";

const EMPTY: Record<NotificationFilter, string> = {
  all: "Nothing yet. Follows, comments and clan news show up here.",
  unread: "You're all caught up.",
  clans: "No clan news yet.",
};

interface NotificationsContainerProps {
  /** A whole page scrolls with the window; the popover scrolls inside itself. */
  isFullPage?: boolean;
  /** An item was opened, so the popover can close. */
  onOpen?: () => void;
}

export function NotificationsContainer({ isFullPage = false, onOpen }: NotificationsContainerProps) {
  const [filter, setFilter] = useState<NotificationFilter>("all");
  const { user, isLoading: isUserLoading, isError: isUserError, refetch } = useCurrentUser();
  const { isOn, count } = useUnreadCount();
  const list = useNotifications(filter);
  const markRead = useMarkRead();

  if (!isOn) return <NotificationMessage title="Notifications are switched off right now." />;
  if (isUserLoading) return <NotificationListSkeleton />;
  if (!user && isUserError) {
    return <NotificationMessage title="We couldn't load your account" onRetry={() => void refetch()} />;
  }
  if (!user) {
    return (
      <NotificationMessage
        title="Log in to see your notifications."
        action={
          <Button
            nativeButton={false}
            render={<Link href={loginPath("/notifications")} onClick={onOpen} />}
          >
            Log in
          </Button>
        }
      />
    );
  }

  const mark = (which: number[] | "all") =>
    markRead.mutate(which, {
      onError: () =>
        toast.add({ type: "error", title: "We couldn't mark that as read. Try again." }),
    });

  return (
    <div className="flex w-full flex-col">
      <PushControlContainer />
      <div
        className={`z-20 flex items-center justify-between gap-2 border-b border-border/40 px-3 py-2.5 sm:px-4 ${
          isFullPage ? "sticky top-16 bg-background/95 backdrop-blur-md" : "bg-card"
        }`}
      >
        <Tabs
          value={filter}
          onValueChange={(value) =>
            setFilter(NOTIFICATION_FILTERS.find((known) => known === value) ?? "all")
          }
        >
          <TabsList>
            <TabsTrigger value="all">All</TabsTrigger>
            <TabsTrigger value="unread">Unread {count > 0 && `(${count})`}</TabsTrigger>
            <TabsTrigger value="clans">Clans</TabsTrigger>
          </TabsList>
        </Tabs>
        {count > 0 && (
          <Button
            type="button"
            variant="ghost"
            size="sm"
            disabled={markRead.isPending}
            onClick={() => mark("all")}
          >
            <Check aria-hidden="true" />
            Mark all as read
          </Button>
        )}
      </div>

      <div className={isFullPage ? "" : "max-h-96 overflow-y-auto overscroll-contain"}>
        {list.isLoading && <NotificationListSkeleton />}
        {list.isError && (
          <NotificationMessage title="We couldn't load your notifications" onRetry={list.retry} />
        )}
        {!list.isLoading && !list.isError && list.notifications.length === 0 && (
          <NotificationMessage title={EMPTY[filter]} />
        )}
        {list.notifications.length > 0 && (
          <ul className="divide-y divide-border/30">
            {list.notifications.map((notification) => (
              <NotificationItem
                key={notification.id}
                notification={notification}
                onMarkRead={(id) => mark([id])}
                onOpen={({ id, is_read }) => {
                  if (!is_read) mark([id]);
                  onOpen?.();
                }}
              />
            ))}
          </ul>
        )}
        {list.hasMore && (
          <div className="flex flex-col items-center gap-2 p-3">
            {list.isLoadMoreError && (
              <p role="alert" className="text-xs text-muted-foreground">
                We couldn’t load more.
              </p>
            )}
            <Button
              type="button"
              variant="outline"
              size="sm"
              disabled={list.isLoadingMore}
              onClick={list.loadMore}
            >
              {list.isLoadingMore ? "Loading…" : "Show more"}
            </Button>
          </div>
        )}
      </div>
    </div>
  );
}
