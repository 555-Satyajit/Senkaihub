"use client";

import { useRef, useState } from "react";
import { ClanConfirmDialog, type ClanConfirmation } from "@/features/clans";
import { runPrivacyAction, useBlockUser } from "@/features/privacy";
import { ReportPersonDialogContainer } from "@/features/report";
import { ProfileMenu } from "../components/ProfileMenu";

interface ProfileMenuContainerProps {
  username: string;
  name: string;
}

/** Reporting or blocking the person whose profile is open. Only for somebody who is signed in. */
export function ProfileMenuContainer({ username, name }: ProfileMenuContainerProps) {
  const block = useBlockUser();
  const triggerRef = useRef<HTMLButtonElement>(null);
  const [confirmation, setConfirmation] = useState<ClanConfirmation | null>(null);

  const [isReporting, setIsReporting] = useState(false);

  const askToBlock = () =>
    setConfirmation({
      title: `Block ${name}?`,
      text:
        "You won't see each other's profile, posts or comments, and you stop following each " +
        "other. They aren't told. You can undo this in Settings.",
      confirmLabel: "Block",
      onConfirm: () =>
        runPrivacyAction(() => block.mutateAsync(username), `You blocked ${name}.`),
    });

  return (
    <>
      <ProfileMenu
        name={name}
        triggerRef={triggerRef}
        onReport={() => setIsReporting(true)}
        onBlock={askToBlock}
      />
      <ReportPersonDialogContainer
        username={username}
        open={isReporting}
        onOpenChange={setIsReporting}
        returnFocusRef={triggerRef}
      />
      <ClanConfirmDialog confirmation={confirmation} onClose={() => setConfirmation(null)} />
    </>
  );
}
