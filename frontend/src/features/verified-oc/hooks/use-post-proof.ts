"use client";

import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { fetchPostProof, submitPostProof, type ProofPayload } from "../api/proof-api";
import { isAlreadyDecided } from "../model/proof";

const postProofKey = (postId: string) => ["posts", "proof", postId] as const;

export function usePostProof(postId: string) {
  return useQuery({
    queryKey: postProofKey(postId),
    queryFn: () => fetchPostProof(postId),
    staleTime: 0, // an admin may have reviewed it since the dialog was last open
  });
}

export function useSubmitPostProof(postId: string) {
  const queryClient = useQueryClient();
  return useMutation({
    mutationFn: (payload: ProofPayload) => submitPostProof(postId, payload),
    onSuccess: (proof) => queryClient.setQueryData(postProofKey(postId), proof),
    onError: (error) => {
      if (isAlreadyDecided(error)) {
        void queryClient.invalidateQueries({ queryKey: postProofKey(postId) });
      }
    },
  });
}
