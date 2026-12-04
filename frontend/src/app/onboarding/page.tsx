import { Suspense } from "react";
import type { Metadata } from "next";
import { OnboardingContainer } from "@/features/auth";

export const metadata: Metadata = {
  title: "Create your profile — SenkaiHub",
  description: "Pick your username and avatar to finish setting up your SenkaiHub account.",
};

export default function OnboardingPage() {
  return (
    <Suspense fallback={<div className="min-h-screen bg-background" />}>
      <OnboardingContainer />
    </Suspense>
  );
}
