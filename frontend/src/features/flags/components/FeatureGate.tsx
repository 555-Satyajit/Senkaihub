"use client";

import type { ReactNode } from "react";
import { useFeatureFlag } from "../hooks/useFeatureFlags";

interface FeatureGateProps {
  flag: string;
  fallback?: ReactNode;
  children: ReactNode;
}

export function FeatureGate({
  flag,
  fallback = null,
  children,
}: FeatureGateProps) {
  const isEnabled = useFeatureFlag(flag);
  if (!isEnabled) {
    return <>{fallback}</>;
  }
  return <>{children}</>;
}
