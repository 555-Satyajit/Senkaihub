import { apiClient } from "@/lib/api/client";
import { ApiRequestError } from "@/lib/api/errors";
import type { components } from "@/lib/api/schema";

export type Proof = components["schemas"]["ProofOut"];
export type ProofPayload = components["schemas"]["ProofIn"];

/** The newest proof of the signed-in user's own post, or null if they never sent one. */
export async function fetchPostProof(postId: string): Promise<Proof | null> {
  const { data, error, response } = await apiClient.GET("/api/posts/{public_id}/proof", {
    params: { path: { public_id: postId } },
  });
  if (error) throw new ApiRequestError(response.status, error);
  return data.proof ?? null;
}

export async function submitPostProof(postId: string, payload: ProofPayload): Promise<Proof> {
  const { data, error, response } = await apiClient.POST("/api/posts/{public_id}/proof", {
    params: { path: { public_id: postId } },
    body: payload,
  });
  if (error) throw new ApiRequestError(response.status, error);
  return data;
}
