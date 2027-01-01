import type { RefObject } from "react";
import { ArrowLeft, Hash, Lock, Settings } from "lucide-react";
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
  const Icon = audience ? Lock : Hash;
  return (
    <header className="sticky top-0 z-30 flex h-16 shrink-0 items-center justify-between gap-3 border-b border-border/50 bg-card/95 px-4 backdrop-blur-md sm:px-6">
      <div className="flex min-w-0 items-center gap-3">
        <Button
          type="button"
          variant="ghost"
          size="icon"
          aria-label="Back to the rooms"
          onClick={onBack}
          className="-ml-1 size-8 shrink-0 rounded-full text-muted-foreground hover:bg-secondary hover:text-foreground md:hidden"
        >
          <ArrowLeft aria-hidden="true" className="size-5" />
        </Button>
        <span
          aria-hidden="true"
          className={`flex size-10 shrink-0 items-center justify-center rounded-2xl ring-1 ring-border/80 ${
            audience ? "bg-accent/15 text-accent" : "bg-secondary text-muted-foreground"
          }`}
        >
          <Icon className="size-4" />
        </span>
        <div className="flex min-w-0 flex-col">
          <h3
            ref={headingRef}
            tabIndex={-1}
            className="truncate font-heading text-sm font-bold text-foreground outline-none"
          >
            {room.name}
          </h3>
          {CONNECTION[connection] ? (
            <p role="status" className="truncate text-[11px] text-accent">
              {CONNECTION[connection]}
            </p>
          ) : (
            about && <p className="truncate text-[11px] text-muted-foreground">{about}</p>
          )}
        </div>
      </div>
      {onSettings && (
        <Button
          type="button"
          variant="ghost"
          size="icon"
          aria-label={`Settings of ${room.name}`}
          onClick={onSettings}
          className="size-9 shrink-0 rounded-full text-muted-foreground hover:bg-secondary hover:text-foreground"
        >
          <Settings aria-hidden="true" className="size-4" />
        </Button>
      )}
    </header>
  );
}
