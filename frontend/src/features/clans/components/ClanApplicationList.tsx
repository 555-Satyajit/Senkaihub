import { Button } from "@/components/ui/button";
import type { ClanApplication } from "../model/clan";
import { clanDate, displayName } from "../model/clan-labels";
import { ClanPersonRow } from "./ClanPersonRow";

interface ClanApplicationListProps {
  applications: ClanApplication[];
  isBusy: boolean;
  onAnswer: (application: ClanApplication, accept: boolean) => void;
}

export function ClanApplicationList({ applications, isBusy, onAnswer }: ClanApplicationListProps) {
  return (
    <ul className="divide-y divide-border/30">
      {applications.map((application) => {
        const name = displayName(application.user);
        return (
          <ClanPersonRow
            key={application.id}
            person={application.user}
            detail={`Applied ${clanDate(application.created_at)}`}
            text={application.message}
            actions={
              <>
                <Button
                  type="button"
                  variant="outline"
                  aria-label={`Reject ${name}`}
                  disabled={isBusy}
                  onClick={() => onAnswer(application, false)}
                >
                  Reject
                </Button>
                <Button
                  type="button"
                  aria-label={`Accept ${name}`}
                  disabled={isBusy}
                  onClick={() => onAnswer(application, true)}
                >
                  Accept
                </Button>
              </>
            }
          />
        );
      })}
    </ul>
  );
}
