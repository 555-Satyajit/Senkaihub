import { cache } from "react";
import { cookies } from "next/headers";
import { apiClient } from "@/lib/api/client";
import type { ClanDetails } from "../model/clan";

export type ClanPageResult =
  | { status: "found"; clan: ClanDetails }
  | { status: "missing" }
  /** The API failed or clans are switched off. The page loads and tries from the browser. */
  | { status: "unavailable" };

/**
 * The clan for a server-rendered page, asked for once per request however many callers need it.
 * The visitor's cookies go along, so `viewer` is right and members can open a suspended clan.
 */
export const fetchClanForPage = cache(async (slug: string): Promise<ClanPageResult> => {
  const cookie = (await cookies()).toString();
  try {
    const { data, response } = await apiClient.GET("/api/clans/{slug}", {
      params: { path: { slug } },
      headers: cookie ? { Cookie: cookie } : undefined,
      cache: "no-store",
    });
    if (data) return { status: "found", clan: data };
    return { status: response.status === 404 ? "missing" : "unavailable" };
  } catch {
    return { status: "unavailable" }; // the API can't be reached
  }
});
