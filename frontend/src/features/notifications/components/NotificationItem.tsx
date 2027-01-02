import type { ReactNode } from "react";
import Link from "next/link";
import {
  Check,
  Crown,
  DoorOpen,
  Download,
  Flag,
  MailOpen,
  MessageSquare,
  Reply,
  Shield,
  Swords,
  Trophy,
  UserPlus,
  Users,
  type LucideIcon,
} from "lucide-react";
import { Avatar, AvatarFallback, AvatarImage } from "@/components/ui/avatar";
import { Button } from "@/components/ui/button";
import { ClanCrest } from "@/features/clans";
import { formatTimeAgo } from "@/features/comments/model/comment-thread";
import type { AppNotification, NotificationKind } from "../model/notification";
import { notificationView } from "../model/notification-view";

const ICONS: Record<NotificationKind, LucideIcon> = {
  follow: UserPlus,
  follow_request: UserPlus,
  comment: MessageSquare,
  reply: Reply,
  clan_application: Users,
  clan_accepted: Users,
  clan_rejected: Users,
  clan_invited: MailOpen,
  clan_role_changed: Shield,
  clan_kicked: DoorOpen,
  clan_leader_changed: Crown,
  clan_disbanded: Users,
  war_matched: Swords,
  war_cancelled: Swords,
  war_result: Trophy,
  report_decided: Flag,
  content_removed: Flag,
  export_ready: Download,
};

interface NotificationItemProps {
  notification: AppNotification;
  onMarkRead: (id: number) => void;
  /** Its link was followed. */
  onOpen: (notification: AppNotification) => void;
}

export function NotificationItem({ notification, onMarkRead, onOpen }: NotificationItemProps) {
  const { subject, text, href, picture } = notificationView(notification);
  const Icon = ICONS[notification.kind];
  const isUnread = !notification.is_read;

  const content: ReactNode = (
    <>
      <span className="relative shrink-0">
        {picture === "clan" ? (
          <ClanCrest
            clan={notification.clan ?? { tag: "?", crest_url: "" }}
            size={40}
            className="size-10 text-xs"
          />
        ) : (
          <Avatar size="lg">
            <AvatarImage src={notification.actor?.avatar_url} alt="" />
            <AvatarFallback>{subject.slice(0, 1).toUpperCase()}</AvatarFallback>
          </Avatar>
        )}
        <span className="absolute -right-1 -bottom-1 flex size-5 items-center justify-center rounded-full border border-border/80 bg-card">
          <Icon aria-hidden="true" className="size-3 text-accent" />
        </span>
      </span>
      <span className="min-w-0 flex-1">
        <span className="block text-sm leading-snug break-words text-muted-foreground">
          {isUnread && <span className="sr-only">Unread: </span>}
          <span className="font-heading font-bold text-foreground">{subject}</span> {text}
        </span>
        <span className="mt-1 block text-xs text-muted-foreground">
          {formatTimeAgo(notification.created_at)}
        </span>
      </span>
    </>
  );

  return (
    <li
      className={`flex items-center gap-2 px-3 transition-colors sm:px-4 ${
        isUnread ? "bg-secondary/40 hover:bg-secondary/70" : "hover:bg-secondary/20"
      }`}
    >
      {href ? (
        <Link
          href={href}
          onClick={() => onOpen(notification)}
          className="flex min-w-0 flex-1 items-start gap-3.5 rounded-lg py-3.5"
        >
          {content}
        </Link>
      ) : (
        <div className="flex min-w-0 flex-1 items-start gap-3.5 py-3.5">{content}</div>
      )}
      {isUnread && (
        <Button
          type="button"
          variant="ghost"
          size="icon-sm"
          aria-label="Mark as read"
          title="Mark as read"
          onClick={() => onMarkRead(notification.id)}
        >
          <Check aria-hidden="true" />
        </Button>
      )}
    </li>
  );
}
