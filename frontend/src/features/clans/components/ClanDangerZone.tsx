"use client";

import { useId, useState } from "react";
import { Button } from "@/components/ui/button";
import {
  Card,
  CardContent,
  CardDescription,
  CardHeader,
  CardTitle,
} from "@/components/ui/card";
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
    <div className="flex flex-col gap-4">
      {successors && (
        <Card className="rounded-[14px] border border-border/60 ring-0">
          <CardHeader>
            <CardTitle>Hand over the clan</CardTitle>
            <CardDescription>Somebody else becomes the leader, and you step down.</CardDescription>
          </CardHeader>
          <CardContent className="flex flex-col items-start gap-3">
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
                  <SelectTrigger id={id} className="w-full max-w-xs data-[size=default]:h-10">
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
                >
                  Hand over…
                </Button>
              </>
            )}
          </CardContent>
        </Card>
      )}
      {onDisband && (
        <Card className="rounded-[14px] border border-destructive/30 ring-0">
          <CardHeader>
            <CardTitle>Disband the clan</CardTitle>
            <CardDescription>
              Everybody leaves at once and the page is gone. This can&apos;t be undone.
            </CardDescription>
          </CardHeader>
          <CardContent>
            <Button type="button" variant="destructive" onClick={onDisband}>
              Disband…
            </Button>
          </CardContent>
        </Card>
      )}
    </div>
  );
}
