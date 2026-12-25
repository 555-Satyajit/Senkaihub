import { BadgeCheck } from "lucide-react";
import { Badge } from "@/components/ui/badge";

/** Shown next to the name of a user whose art profile an admin has verified. */
export function VerifiedArtistBadge() {
  return (
    <Badge variant="outline" className="gap-1.5 border-accent/40 bg-accent/15 px-2.5 font-semibold text-accent">
      <BadgeCheck aria-hidden="true" />
      Verified Artist
    </Badge>
  );
}
