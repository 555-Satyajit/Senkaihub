import type { ComponentType } from "react";
import {
  Ban,
  Bell,
  BellRing,
  Bookmark,
  Bug,
  Download,
  FileText,
  LifeBuoy,
  Lock,
  Moon,
  Pencil,
  ScrollText,
  ShieldCheck,
  UserRound,
} from "lucide-react";
import {
  NotificationGroupsContainer,
  PopupSettingsContainer,
  PopupTimesContainer,
} from "@/features/notifications";
import { EDIT_PROFILE_PATH } from "@/features/profile";
import { SUPPORT_EMAIL, supportMailto } from "@/lib/support";
import type { SettingsMenuItem } from "../components/SettingsMenu";
import { AccountDetailsContainer } from "./AccountDetailsContainer";
import { BlockedAccountsContainer } from "./BlockedAccountsContainer";
import { DataExportContainer } from "./DataExportContainer";
import { PrivateAccountContainer } from "./PrivateAccountContainer";
import { SavedPostsContainer } from "./SavedPostsContainer";

export type Section = 
  | "account"
  | "private"
  | "blocked"
  | "groups"
  | "popups"
  | "times"
  | "saved"
  | "data";

interface SectionMeta {
  label: string;
  description: string;
  icon: ComponentType<{ className?: string }>;
  Panel: ComponentType;
}

export const SECTIONS: Record<Section, SectionMeta> = {
  account: {
    label: "Account details",
    description: "Your email and username",
    icon: UserRound,
    Panel: AccountDetailsContainer,
  },
  private: {
    label: "Private account",
    description: "Who follows you",
    icon: Lock,
    Panel: PrivateAccountContainer,
  },
  blocked: {
    label: "Blocked accounts",
    description: "People you don't want to see",
    icon: Ban,
    Panel: BlockedAccountsContainer,
  },
  groups: {
    label: "What you get",
    description: "Comments, clans and wars",
    icon: Bell,
    Panel: NotificationGroupsContainer,
  },
  popups: {
    label: "Popups",
    description: "This device and privacy",
    icon: BellRing,
    Panel: PopupSettingsContainer,
  },
  times: {
    label: "Pause and quiet hours",
    description: "When popups may appear",
    icon: Moon,
    Panel: PopupTimesContainer,
  },
  saved: {
    label: "Saved posts",
    description: "Posts you bookmarked",
    icon: Bookmark,
    Panel: SavedPostsContainer,
  },
  data: {
    label: "Download my data",
    description: "A copy of everything you made",
    icon: Download,
    Panel: DataExportContainer,
  },
};

type Row = SettingsMenuItem<Section>;
type Group = { title: string; items: Row[] };

export const sectionRow = (section: Section): Row => {
  const { label, description, icon } = SECTIONS[section];
  return { section, label, description, icon };
};

/** The menu, without what this server has switched off. "Log out" and the danger zone come after it. */
export function settingsGroups(has: { notifications: boolean; popups: boolean }): Group[] {
  return [
    {
      title: "Account",
      items: [
        sectionRow("account"),
        {
          href: EDIT_PROFILE_PATH,
          label: "Edit profile",
          description: "Name, bio, avatar and banner",
          icon: Pencil,
        },
      ],
    },
    { title: "Privacy and safety", items: [sectionRow("private"), sectionRow("blocked")] },
    ...(has.notifications ? [{ title: "Notifications", items: [sectionRow("groups")] }] : []),
    ...(has.notifications && has.popups
      ? [{ title: "Popups", items: [sectionRow("popups"), sectionRow("times")] }]
      : []),
    { title: "Content", items: [sectionRow("saved")] },
    {
      title: "Support and about",
      items: [
        {
          href: "/support",
          label: "Help and contact",
          description: "Questions, appeals and copyright",
          icon: LifeBuoy,
        },
        {
          href: supportMailto("Problem report"),
          label: "Report a problem",
          description: `Email ${SUPPORT_EMAIL}`,
          icon: Bug,
        },
        {
          href: "/guidelines",
          label: "Community guidelines",
          description: "What is and isn't allowed",
          icon: ScrollText,
        },
        {
          href: "/terms",
          label: "Terms",
          description: "The agreement between us",
          icon: FileText,
        },
        {
          href: "/privacy",
          label: "Privacy Policy",
          description: "What we collect and why",
          icon: ShieldCheck,
        },
      ],
    },
  ];
}
