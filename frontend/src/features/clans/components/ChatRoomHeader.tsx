import type { RefObject } from "react";
import { ArrowLeft, Settings } from "lucide-react";
import { Button } from "@/components/ui/button";
import type { RealtimeConnection } from "@/features/realtime";
import type { ChatRoom } from "../model/clan";

const CONNECTION: Record<RealtimeConnection, string | null> = {
  live: null,
  down: "Reconnecting…",
  replaced: "Live in a newer tab. This one checks every 15 seconds.",
};

interface ChatRoomHeaderProps {
  room: ChatRoom;
  /** For example "Officer and up"; null when it is for everyone. */
  audience: string | null;
  connection: RealtimeConnection;
  headingRef: RefObject<HTMLHeadingElement | null>;
  /** On a phone the room covers the page. */
  onBack: () => void;
  /** Missing for members who don't manage rooms. */
  onSettings?: () => void;
}

export function ChatRoomHeader({
  room,
  audience,
  connection,
  headingRef,
  onBack,
  onSettings,
}: ChatRoomHeaderProps) {
  const about = [audience, room.description].filter(Boolean).join(" · ");
  return (
    <header className="flex items-center gap-2 border-b border-border/50 pb-2">
      <Button
        type="button"
        variant="ghost"
        size="icon-lg"
        aria-label="Back to the rooms"
        onClick={onBack}
        className="md:hidden"
      >
        <ArrowLeft aria-hidden="true" />
      </Button>
      <div className="min-w-0 flex-1">
        <h3
          ref={headingRef}
          tabIndex={-1}
          className="truncate font-heading text-sm font-bold text-foreground outline-none"
        >
          {room.name}
        </h3>
        {about && <p className="truncate text-xs text-muted-foreground">{about}</p>}
        <p role="status" className="text-xs text-accent">
          {CONNECTION[connection]}
        </p>
      </div>
      {onSettings && (
        <Button
          type="button"
          variant="ghost"
          size="icon-lg"
          aria-label={`Settings of ${room.name}`}
          onClick={onSettings}
        >
          <Settings aria-hidden="true" />
        </Button>
      )}
    </header>
  );
}
