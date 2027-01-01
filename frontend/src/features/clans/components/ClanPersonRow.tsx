import type { ReactNode } from "react";
import Link from "next/link";
import { Avatar, AvatarFallback, AvatarImage } from "@/components/ui/avatar";
import type { ClanPerson } from "../model/clan";
import { displayName } from "../model/clan-labels";

interface ClanPersonRowProps {
  person: ClanPerson;
  /** A line under the name. */
  detail: ReactNode;
  /** A longer text they wrote, on its own lines. */
  text?: string;
  actions?: ReactNode;
}

/** Somebody in a clan list, with what can be done about them. */
export function ClanPersonRow({ person, detail, text, actions }: ClanPersonRowProps) {
  const name = displayName(person);
  return (
    <li className="flex flex-wrap items-center justify-between gap-3 py-3">
      <div className="flex min-w-0 flex-1 basis-48 items-start gap-3">
        <Avatar size="lg">
          <AvatarImage src={person.avatar_url} alt="" />
          <AvatarFallback>{name.slice(0, 1).toUpperCase()}</AvatarFallback>
        </Avatar>
        <div className="min-w-0">
          <p className="flex min-w-0 flex-wrap items-baseline gap-x-2 text-sm">
            <Link
              href={`/profile/${person.username}`}
              className="max-w-full truncate font-semibold text-foreground hover:underline"
            >
              {name}
            </Link>
            <span className="max-w-full truncate text-xs text-muted-foreground">@{person.username}</span>
          </p>
          <p className="text-xs text-muted-foreground">{detail}</p>
          {text && <p className="mt-1 text-sm break-words whitespace-pre-line text-foreground">{text}</p>}
        </div>
      </div>
      {actions && <div className="flex shrink-0 items-center gap-2">{actions}</div>}
    </li>
  );
}
