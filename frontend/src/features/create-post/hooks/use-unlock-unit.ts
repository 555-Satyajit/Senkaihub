"use client";

import { useState } from "react";
import { highestUnit, parseUnit } from "@/features/tracker";
import { UNLOCK_UNIT_ID } from "../components/VaultTargetFields";
import type { PostTarget } from "../model/clan-target";

/** "Safe after episode": the author's own progress until they change it, and never a guess. */
export function useUnlockUnit(target: PostTarget) {
  const [typed, setTyped] = useState<string | null>(null);
  const [showProblem, setShowProblem] = useState(false);
  const vault = target.status === "vault" ? target.vault : null;
  const text = typed ?? (vault?.my_unit ? String(vault.my_unit) : "");
  const unit = vault ? parseUnit(text, 1, highestUnit(vault.series)) : null;
  return {
    text,
    /** Null while it isn't a valid one, and outside a vault. */
    unit,
    showProblem: showProblem && unit === null,
    change: (value: string) => {
      setTyped(value);
      setShowProblem(false);
    },
    /** Says what is wrong and moves there. */
    reportProblem: () => {
      setShowProblem(true);
      document.getElementById(UNLOCK_UNIT_ID)?.focus();
    },
  };
}
