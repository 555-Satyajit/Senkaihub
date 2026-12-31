"use client";

import { useMutation, useQueryClient } from "@tanstack/react-query";
import { createClan } from "../api/clans-api";
import { clanKeys } from "./clan-keys";

export function useCreateClan() {
  const queryClient = useQueryClient();
  return useMutation({
    mutationFn: createClan,
    onSuccess: (clan) => {
      queryClient.setQueryData(clanKeys.detail(clan.slug), clan);
      // Not awaited: the caller moves on to the clan's page.
      void queryClient.invalidateQueries({ queryKey: clanKeys.all });
    },
  });
}
