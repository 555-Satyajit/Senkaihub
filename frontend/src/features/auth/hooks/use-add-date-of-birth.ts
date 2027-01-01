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
      queryClient.setQueryData(currentUserKey, user);
    },
  });
}
