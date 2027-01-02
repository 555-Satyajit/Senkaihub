import type { AppNotification } from "./notification";

export interface NotificationView {
  /** Who it is about, shown in bold: a person or a clan. */
  subject: string;
  /** The rest of the sentence. */
  text: string;
  /** Where opening it leads; null when there is nothing left to open. */
  href: string | null;
  /** Whose picture goes with it. */
  picture: "person" | "clan";
}

const ROLE_NAMES: Record<string, string> = {
  co_leader: "a co-leader",
  officer: "an officer",
  member: "a member",
};

const WAR_OUTCOMES: Record<string, string> = {
  win: "won its clan war!",
  loss: "lost its clan war",
  draw: "drew its clan war",
  bye: "got a point for its war without an opponent",
};

const REMOVAL_REASONS: Record<string, string> = {
  offensive: "offensive content",
  politics_religion: "politics or religion",
  harassment: "harassment",
  spam: "spam",
};

/** The sentence and link for a notification. Missing parts were hidden or deleted meanwhile. */
export function notificationView(notification: AppNotification): NotificationView {
  const { kind, actor, clan, post } = notification;
  const person = actor ? actor.display_name || actor.username : "Someone";
  const clanName = clan?.name ?? "A clan";
  const clanHref = clan?.slug ? `/clan/${clan.slug}` : null;

  const warHref = clanHref && `${clanHref}?tab=wars`;

  const aboutPost = (text: string): NotificationView => ({
    subject: person,
    text: post?.title ? `${text} “${post.title}”` : text,
    href: post ? `/post/${post.public_id}` : null,
    picture: "person",
  });
  const fromClan = (text: string, href = clanHref): NotificationView => ({
    subject: clanName,
    text,
    href,
    picture: "clan",
  });

  switch (kind) {
    case "follow":
      return {
        subject: person,
        text: "started following you",
        href: actor ? `/profile/${actor.username}` : null,
        picture: "person",
      };
    case "follow_request":
      return {
        subject: person,
        text: "asked to follow you",
        href: actor ? "/settings?section=private" : null,
        picture: "person",
      };
    case "comment":
      return aboutPost("commented on your post");
    case "reply":
      return aboutPost("replied to you on");
    case "clan_application":
      return {
        subject: person,
        text: `asked to join ${clan?.name ?? "your clan"}`,
        href: clanHref && `${clanHref}?tab=manage`,
        picture: "person",
      };
    case "clan_invited":
      return {
        subject: person,
        text: `invited you to join ${clan?.name ?? "a clan"}`,
        href:
          clan && notification.invite_code
            ? `/invite/${encodeURIComponent(notification.invite_code)}`
            : null,
        picture: "person",
      };
    case "clan_accepted":
      return fromClan("accepted your application. Welcome!");
    case "clan_rejected":
      return fromClan("turned down your application");
    case "clan_role_changed":
      return fromClan(`made you ${ROLE_NAMES[notification.role ?? ""] ?? "something new"}`);
    case "clan_kicked":
      return fromClan("removed you from the clan");
    case "clan_leader_changed":
      return fromClan(notification.is_new_leader ? "is yours to lead now" : "has a new leader");
    case "clan_disbanded":
      return fromClan("was disbanded", null);
    case "war_matched":
      return fromClan(
        notification.has_bye
          ? "has no opponent in this clan war and gets a point for it"
          : "has an opponent in this clan war. Time to draw!",
        warHref,
      );
    case "war_cancelled":
      return fromClan("has no war this week: it was cancelled", warHref);
    case "war_result":
      return fromClan(WAR_OUTCOMES[notification.war_outcome ?? ""] ?? "finished its clan war", warHref);
    case "report_decided":
      return {
        subject: "SenkaiHub",
        text: notification.is_upheld
          ? "agreed with your report"
          : "found nothing against the rules in what you reported",
        href: null,
        picture: "person",
      };
    case "export_ready":
      return {
        subject: "SenkaiHub",
        text: "has your data ready to download",
        href: "/settings?section=data",
        picture: "person",
      };
    case "content_removed": {
      const why = REMOVAL_REASONS[notification.reason ?? ""] ?? "breaking the community guidelines";
      return {
        subject: "SenkaiHub",
        text: `removed your ${notification.about} for ${why}. You can appeal through Support`,
        href: "/support",
        picture: "person",
      };
    }
  }
}

/** The bell's label, so the count isn't only a dot. */
export function bellLabel(unreadCount: number): string {
  return unreadCount > 0 ? `Notifications, ${unreadCount} unread` : "Notifications";
}
