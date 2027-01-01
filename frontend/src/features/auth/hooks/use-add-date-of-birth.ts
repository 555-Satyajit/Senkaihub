"use client";

import { useMutation, useQueryClient } from "@tanstack/react-query";
import { addDateOfBirth } from "../api/auth-api";
import { toIsoDate, type DateOfBirthFormValues } from "../model/date-of-birth";
import { currentUserKey } from "./use-current-user";

export function useAddDateOfBirth() {
  const queryClient = useQueryClient();

  return useMutation({
    mutationFn: (values: DateOfBirthFormValues) => addDateOfBirth(toIsoDate(values.dateOfBirth)),
    onSuccess: (user) => {
      // Until now the server answered as if they were signed out.
      void queryClient.invalidateQueries({ refetchType: "none" });
      queryClient.setQueryData(currentUserKey, user);
    },
  });
}
