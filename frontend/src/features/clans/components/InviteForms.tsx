"use client";

import { useId, useState, type FormEvent } from "react";
import { Button } from "@/components/ui/button";
import { Input } from "@/components/ui/input";
import { Label } from "@/components/ui/label";
import {
  Select,
  SelectContent,
  SelectItem,
  SelectTrigger,
  SelectValue,
} from "@/components/ui/select";
import type { ClanInviteInput } from "../model/clan";

const LIFETIMES = [
  { value: 1, label: "1 day" },
  { value: 7, label: "7 days" },
  { value: 30, label: "30 days" },
] as const;
const MAX_USES = 50;

interface InviteFormsProps {
  isBusy: boolean;
  /** Resolves to true once the invite exists. */
  onCreate: (input: ClanInviteInput) => Promise<boolean>;
}

/** Invite one person by username, or make a link. */
export function InviteForms({ isBusy, onCreate }: InviteFormsProps) {
  const id = useId();
  const [username, setUsername] = useState("");
  const [days, setDays] = useState<(typeof LIFETIMES)[number]["value"]>(7);
  const [uses, setUses] = useState("1");
  const name = username.trim().replace(/^@/, "");

  const invitePerson = async (event: FormEvent) => {
    event.preventDefault();
    if (name && (await onCreate({ username: name }))) setUsername("");
  };
  const makeLink = (event: FormEvent) => {
    event.preventDefault();
    void onCreate({ expires_in_days: days, max_uses: Number(uses) });
  };

  return (
    <div className="grid gap-4 md:grid-cols-2">
      <form
        onSubmit={(event) => void invitePerson(event)}
        className="flex flex-col gap-3 rounded-lg border border-border/50 p-4"
      >
        <div className="flex flex-col gap-1.5">
          <Label htmlFor={`${id}-username`}>Invite someone by username</Label>
          <Input
            id={`${id}-username`}
            value={username}
            onChange={(event) => setUsername(event.target.value)}
            maxLength={50}
            required
            autoComplete="off"
            autoCapitalize="none"
            spellCheck={false}
            aria-describedby={`${id}-username-hint`}
            className="h-10"
          />
          <p id={`${id}-username-hint`} className="text-xs text-muted-foreground">
            They get a notification and have 7 days to answer.
          </p>
        </div>
        <Button type="submit" disabled={isBusy || !name} className="self-start">
          Send invite
        </Button>
      </form>

      <form
        onSubmit={makeLink}
        className="flex flex-col gap-3 rounded-lg border border-border/50 p-4"
      >
        <div className="flex flex-wrap gap-4">
          <div className="flex flex-col gap-1.5">
            <Label id={`${id}-days`}>Link works for</Label>
            <Select
              items={LIFETIMES}
              value={days}
              onValueChange={(value) => value !== null && setDays(value)}
            >
              <SelectTrigger aria-labelledby={`${id}-days`} className="min-w-28">
                <SelectValue />
              </SelectTrigger>
              <SelectContent align="start">
                {LIFETIMES.map(({ value, label }) => (
                  <SelectItem key={value} value={value}>
                    {label}
                  </SelectItem>
                ))}
              </SelectContent>
            </Select>
          </div>
          <div className="flex flex-col gap-1.5">
            <Label htmlFor={`${id}-uses`}>How many people</Label>
            <Input
              id={`${id}-uses`}
              type="number"
              inputMode="numeric"
              min={1}
              max={MAX_USES}
              step={1}
              required
              value={uses}
              onChange={(event) => setUses(event.target.value)}
              className="w-24"
            />
          </div>
        </div>
        <p className="text-xs text-muted-foreground">
          Anyone with the link can join, without an application.
        </p>
        <Button type="submit" disabled={isBusy} className="self-start">
          Create link
        </Button>
      </form>
    </div>
  );
}
