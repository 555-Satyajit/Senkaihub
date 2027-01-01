import { ShieldAlert } from "lucide-react";

/** Only members ever see it: for everybody else a suspended clan doesn't exist. */
export function ClanSuspendedNotice({ isLeader }: { isLeader: boolean }) {
  return (
    <div
      role="status"
      className="flex items-start gap-3 rounded-lg border border-destructive/40 bg-destructive/10 px-4 py-3 text-sm"
    >
      <ShieldAlert aria-hidden="true" className="mt-0.5 size-5 shrink-0 text-destructive" />
      <div>
        <p className="font-semibold text-foreground">This clan is suspended</p>
        <p className="text-muted-foreground">
          Only its members can see it, and nothing in it can change.
          {!isLeader && " You can still leave."}
        </p>
      </div>
    </div>
  );
}
