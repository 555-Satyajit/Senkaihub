import type { ChatMessage, ClanMember, ClanViewer } from "./clan";
import { memberActions } from "./member-actions";

export interface MessageRights {
  canReport: boolean;
  canDelete: boolean;
  canMute: boolean;
  canUnmute: boolean;
}

interface Situation {
  viewer: ClanViewer;
  username: string;
  /** The author's place in the clan; undefined when they left or it isn't known yet. */
  author: ClanMember | undefined;
}

/** What the viewer may do with a message. The server decides the same way. */
export function messageRights(message: ChatMessage, situation: Situation): MessageRights {
  const { viewer, username, author } = situation;
  if (message.deleted) {
    return { canReport: false, canDelete: false, canMute: false, canUnmute: false };
  }
  const isOwn = message.author.username === username;
  const isBelow = !author || memberActions(viewer, author).canKick;
  const canMute = author !== undefined && memberActions(viewer, author).canMute;
  return {
    canReport: !isOwn,
    canDelete: isOwn || (isBelow && viewer.permissions.includes("moderate_content")),
    canMute: canMute && !author.muted_until,
    canUnmute: canMute && Boolean(author.muted_until),
  };
}
