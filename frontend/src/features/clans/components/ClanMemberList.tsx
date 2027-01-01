import type { ReactNode } from "react";
import type { ClanMember, RoleTitles } from "../model/clan";
import { CLAN_ROLES, clanDate, roleTitle } from "../model/clan-labels";
import { muteEnd } from "../model/mute";
import { ClanPersonRow } from "./ClanPersonRow";

interface ClanMemberListProps {
  members: ClanMember[];
  titles: RoleTitles;
  renderActions: (member: ClanMember) => ReactNode;
}

/** Members under the clan's own name for each role, highest first. */
export function ClanMemberList({ members, titles, renderActions }: ClanMemberListProps) {
  return (
    <div className="flex flex-col gap-6">
      {CLAN_ROLES.map((role) => {
        const group = members.filter((member) => member.role === role);
        if (group.length === 0) return null;
        return (
          <section key={role} aria-labelledby={`clan-role-${role}`}>
            <h2
              id={`clan-role-${role}`}
              className="border-b border-border/50 pb-2 font-heading text-sm font-bold text-foreground"
            >
              {roleTitle(role, titles)}{" "}
              <span className="font-normal text-muted-foreground">({group.length})</span>
            </h2>
            <ul className="divide-y divide-border/30">
              {group.map((member) => (
                <ClanPersonRow
                  key={member.username}
                  person={member}
                  detail={[
                    `Joined ${clanDate(member.joined_at)}`,
                    member.muted_until && `Muted until ${muteEnd(member.muted_until)}`,
                  ]
                    .filter(Boolean)
                    .join(" · ")}
                  actions={renderActions(member)}
                />
              ))}
            </ul>
          </section>
        );
      })}
    </div>
  );
}
