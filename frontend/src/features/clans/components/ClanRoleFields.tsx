"use client";

import type { ClanRole } from "../model/clan";
import { CLAN_ROLES, ROLE_LABELS } from "../model/clan-labels";
import { TITLE_MAX } from "../model/create-clan-form";
import { ClanTextField } from "./ClanTextField";

const WHAT_THEY_DO: Record<ClanRole, string> = {
  leader: "Runs the clan. The only one who can hand it over or disband it.",
  co_leader: "Edits the clan and picks officers, on top of what officers do.",
  officer: "Answers applications, and can kick or ban members.",
  member: "Takes part. No management tools.",
};

/** The four roles are fixed; a clan can only give them its own names. */
export function ClanRoleFields() {
  return (
    <>
      <p className="text-sm text-muted-foreground">
        Every clan has the same four roles. Give them your own titles, or leave them blank.
      </p>
      {CLAN_ROLES.map((role) => (
        <ClanTextField
          key={role}
          name={`roleTitles.${role}`}
          label={`${ROLE_LABELS[role]} title`}
          maxLength={TITLE_MAX}
          placeholder={ROLE_LABELS[role]}
          hint={WHAT_THEY_DO[role]}
        />
      ))}
    </>
  );
}
