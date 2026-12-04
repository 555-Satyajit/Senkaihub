import { Suspense } from "react";
import type { Metadata } from "next";
import { LoginContainer } from "@/features/auth";

export const metadata: Metadata = {
  title: "Sign in — SenkaiHub",
  description: "Sign in to SenkaiHub with Google to join your clan.",
};

export default function LoginPage() {
  return (
    <Suspense fallback={<div className="min-h-screen bg-background" />}>
      <LoginContainer />
    </Suspense>
  );
}
