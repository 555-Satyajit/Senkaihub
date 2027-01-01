"use client";

import { useId, useState } from "react";
import { Button } from "@/components/ui/button";
import { Label } from "@/components/ui/label";
import {
  Select,
  SelectContent,
  SelectItem,
  SelectTrigger,
  SelectValue,
} from "@/components/ui/select";
import type { ClanMember } from "../model/clan";
import { displayName } from "../model/clan-labels";

interface ClanDangerZoneProps {
  /** Who could lead the clan next. Null hides the hand-over. */
  successors: ClanMember[] | null;
  onTransfer: (member: ClanMember) => void;
  /** Null when the viewer can't disband the clan. */
  onDisband: (() => void) | null;
}

export function ClanDangerZone({ successors, onTransfer, onDisband }: ClanDangerZoneProps) {
  const id = useId();
  const [username, setUsername] = useState<string | null>(null);
  // The one picked may have left meanwhile.
  const chosen = successors?.find((member) => member.username === username);

  return (
    <div className="flex flex-col divide-y divide-border/50">
      {successors && (
        <section className="flex flex-col items-start gap-3 pb-7 pt-1">
          <div className="space-y-1">
            <h4 className="font-heading text-base font-bold text-foreground">Hand over the clan</h4>
            <p className="text-sm text-muted-foreground">
              Somebody else becomes the leader, and you step down.
            </p>
          </div>
          {successors.length === 0 ? (
            <p className="text-sm text-muted-foreground">There is nobody else in the clan yet.</p>
          ) : (
            <>
              <Label htmlFor={id}>New leader</Label>
              <Select
                items={Object.fromEntries(successors.map((m) => [m.username, displayName(m)]))}
                value={chosen?.username ?? null}
                onValueChange={setUsername}
              >
                <SelectTrigger
                  id={id}
                  className="w-full max-w-xs rounded-[10px] border-border/50 bg-secondary/40 data-[size=default]:h-10"
                >
                  <SelectValue placeholder="Choose a member" />
                </SelectTrigger>
                <SelectContent>
                  {successors.map((member) => (
                    <SelectItem key={member.username} value={member.username}>
                      {displayName(member)}
                    </SelectItem>
                  ))}
                </SelectContent>
              </Select>
              <Button
                type="button"
                variant="destructive"
                disabled={!chosen}
                onClick={() => chosen && onTransfer(chosen)}
                className="h-9 rounded-[8px] px-4"
              >
                Hand over…
              </Button>
            </>
          )}
        </section>
      )}
      {onDisband && (
        <section className="flex flex-col items-start gap-3 py-7">
          <div className="space-y-1">
            <h4 className="font-heading text-base font-bold text-destructive">Disband the clan</h4>
            <p className="text-sm text-muted-foreground">
              Everybody leaves at once and the page is gone. This can&apos;t be undone.
            </p>
          </div>
          <Button
            type="button"
            variant="destructive"
            onClick={onDisband}
            className="h-9 rounded-[8px] px-4"
          >
            Disband…
          </Button>
        </section>
      )}
    </div>
  );
}
