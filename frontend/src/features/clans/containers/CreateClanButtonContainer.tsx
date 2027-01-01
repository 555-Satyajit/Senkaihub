"use client";

import { useState } from "react";
import { usePathname, useRouter } from "next/navigation";
import { Plus } from "lucide-react";
import { Button } from "@/components/ui/button";
import {
  Dialog,
  DialogContent,
  DialogDescription,
  DialogHeader,
  DialogTitle,
} from "@/components/ui/dialog";
import { Skeleton } from "@/components/ui/skeleton";
import { loginPath, useCurrentUser } from "@/features/auth";
import { useFeatureFlag } from "@/features/flags/hooks/useFeatureFlags";
import { ClanMembershipError } from "../components/ClanMembershipError";
import { useMyClan } from "../hooks/use-clans";
import { CreateClanContainer } from "./CreateClanContainer";

/** "Create clan" and its dialog. Not shown to somebody who has a clan, or while creating is off. */
export function CreateClanButtonContainer() {
  const router = useRouter();
  const pathname = usePathname();
  const { user } = useCurrentUser();
  const mine = useMyClan();
  const enabled = useFeatureFlag("clans.create");
  const [open, setOpen] = useState(false);

  if (!enabled || mine.clan) return null;
  if (mine.isError) return <ClanMembershipError onRetry={mine.retry} />;
  if (!mine.isKnown) return <Skeleton className="h-9 w-28 rounded-lg" />;

  return (
    <>
      <Button
        type="button"
        size="lg"
        onClick={() =>
          user ? setOpen(true) : router.push(loginPath(`${pathname}${window.location.search}`))
        }
      >
        <Plus aria-hidden="true" />
        Create clan
      </Button>
      <Dialog open={open} onOpenChange={setOpen}>
        <DialogContent className="custom-scrollbar max-h-[90dvh] overflow-y-auto overscroll-contain sm:max-w-2xl">
          <DialogHeader>
            <DialogTitle>Create a clan</DialogTitle>
            <DialogDescription>You can belong to one clan at a time.</DialogDescription>
          </DialogHeader>
          <CreateClanContainer onCreated={() => setOpen(false)} onCancel={() => setOpen(false)} />
        </DialogContent>
      </Dialog>
    </>
  );
}
