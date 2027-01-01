"use client";

import { ChatReportDialog } from "../components/ChatReportDialog";
import { ClanConfirmDialog } from "../components/ClanConfirmDialog";
import { useReportMessage } from "../hooks/use-chat-rooms";
import { runClanAction } from "../hooks/use-clan-actions";
import type { ChatMessage } from "../model/clan";

/** What the viewer picked from a message's menu that needs a question first. */
export type MessageQuestion = { about: "report" | "delete"; message: ChatMessage } | null;

interface ChatMessageDialogsContainerProps {
  question: MessageQuestion;
  onClose: () => void;
  onDelete: (messageId: number) => Promise<void>;
}

export function ChatMessageDialogsContainer({
  question,
  onClose,
  onDelete,
}: ChatMessageDialogsContainerProps) {
  const report = useReportMessage();
  const message = question?.message;
  return (
    <>
      <ChatReportDialog
        message={question?.about === "report" ? question.message : null}
        onClose={onClose}
        onReport={async (reason) =>
          !message ||
          runClanAction(
            () => report.mutateAsync({ id: message.id, reason }),
            "Thanks. Our moderators will look at it.",
          )
        }
      />
      <ClanConfirmDialog
        confirmation={
          question?.about === "delete"
            ? {
                title: "Delete this message?",
                text: "Its text disappears for everyone in the room.",
                confirmLabel: "Delete",
                onConfirm: () =>
                  runClanAction(() => onDelete(question.message.id), "Message deleted."),
              }
            : null
        }
        onClose={onClose}
      />
    </>
  );
}
