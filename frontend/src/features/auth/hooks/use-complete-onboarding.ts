"use client";

import { useMutation, useQueryClient } from "@tanstack/react-query";
import { completeOnboarding } from "../api/auth-api";
import { toIsoDate } from "../model/date-of-birth";
import type { OnboardingFormValues } from "../model/onboarding-schema";
import { currentUserKey } from "./use-current-user";

// Not optimistic: the server can reject the username, so wait for its answer.
export function useCompleteOnboarding() {
  const queryClient = useQueryClient();

  return useMutation({
    mutationFn: (values: OnboardingFormValues) =>
      completeOnboarding({
        username: values.username,
        avatar_url: values.avatarUrl,
        accept_terms: values.acceptTerms,
        date_of_birth: toIsoDate(values.dateOfBirth),
      }),
    onSuccess: (user) => {
      queryClient.setQueryData(currentUserKey, user);
    },
  });
}
