import type { components } from "@/lib/api/schema";

type Schemas = components["schemas"];

export type ClanCardData = Schemas["ClanCardOut"];
export type ClanDetails = Schemas["ClanDetailOut"];
export type ClanMini = Schemas["ClanMiniOut"];
export type ClanViewer = Schemas["ClanViewerOut"];
export type ClanPerson = Schemas["ClanPersonOut"];
export type ClanMember = Schemas["ClanMemberOut"];
export type ClanApplication = Schemas["ClanApplicationOut"];
export type ClanBan = Schemas["ClanBanOut"];
export type ClanInvite = Schemas["ClanInviteOut"];
export type ClanInviteInput = Schemas["ClanInviteIn"];
export type ClanInvitePreview = Schemas["ClanInvitePreviewOut"];
export type ClanEventEntry = Schemas["ClanEventOut"];
export type ClanEventPage = Schemas["ClanEventPageOut"];
export type MyClan = Schemas["MyClanOut"];
export type ClanCreatePayload = Schemas["ClanCreateIn"];
export type ClanUpdatePayload = Schemas["ClanUpdateIn"];

export type ClanVault = Schemas["ClanVaultOut"];
export type LockedPosts = Schemas["LockedPostsOut"];

export type ChatRoom = Schemas["ChatRoomOut"];
export type ChatRooms = Schemas["ChatRoomsOut"];
export type ChatRoomInput = Schemas["ChatRoomIn"];
export type ChatMessage = Schemas["ChatMessageOut"];
export type ChatQuote = Schemas["ChatQuoteOut"];
export type ChatMessagePage = Schemas["ChatMessagePageOut"];
export type ChatReportReason = Schemas["ChatReportIn"]["reason"];
export type MuteHours = Schemas["ChatMuteIn"]["hours"];

export type ClanFocus = Schemas["ClanFocusOut"];
export type JoinPolicy = ClanCardData["join_policy"];
export type ClanRole = ClanMember["role"];
/** Every role but leader, which only changes hands through a transfer. */
export type AssignableRole = Exclude<ClanRole, "leader">;
export type RoleTitles = ClanDetails["role_titles"];
