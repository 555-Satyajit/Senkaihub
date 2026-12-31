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
import { loginPath, useCurrentUser } from "@/features/auth";
import { useFeatureFlag } from "@/features/flags/hooks/useFeatureFlags";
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

  if (!enabled || !mine.isKnown || mine.clan) return null;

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
        <DialogContent className="max-h-[90dvh] overflow-y-auto overscroll-contain sm:max-w-lg">
          <DialogHeader>
            <DialogTitle>Create a clan</DialogTitle>
            <DialogDescription>You can belong to one clan at a time.</DialogDescription>
          </DialogHeader>
          <CreateClanContainer onCreated={() => setOpen(false)} />
        </DialogContent>
      </Dialog>
    </>
  );
}
