import { API_BASE_URL, apiClient, getCsrfToken } from "@/lib/api/client";
import type { components } from "@/lib/api/schema";

export type CurrentUser = components["schemas"]["MeOut"];
export type OnboardingPayload = components["schemas"]["OnboardingIn"];
export type UsernameAvailability = components["schemas"]["UsernameAvailabilityOut"];

/** The signed-in user, or null for guests. */
export async function fetchCurrentUser(): Promise<CurrentUser | null> {
  const { data, error, response } = await apiClient.GET("/api/users/me");
  if (response.status === 401) return null;
  if (error) throw error;
  return data;
}

export async function completeOnboarding(payload: OnboardingPayload): Promise<CurrentUser> {
  const { data, error } = await apiClient.POST("/api/users/me/onboarding", { body: payload });
  if (error) throw error;
  return data;
}

/** For an account that finished signing up before we asked. */
export async function addDateOfBirth(dateOfBirth: string): Promise<CurrentUser> {
  const { data, error } = await apiClient.POST("/api/users/me/date-of-birth", {
    body: { date_of_birth: dateOfBirth },
  });
  if (error) throw error;
  return data;
}

/** Hides the account now; it is erased 30 days later. The server ends every session. */
export async function requestAccountDeletion(username: string): Promise<void> {
  const { error } = await apiClient.POST("/api/users/me/deletion", {
    body: { confirm_username: username },
  });
  if (error) throw error;
}

/** Calls the deletion off. */
export async function keepAccount(): Promise<CurrentUser> {
  const { data, error } = await apiClient.DELETE("/api/users/me/deletion");
  if (error) throw error;
  return data;
}

export async function checkUsernameAvailability(
  username: string,
  signal?: AbortSignal,
): Promise<UsernameAvailability> {
  const { data, error } = await apiClient.GET("/api/users/username-availability", {
    params: { query: { username } },
    signal,
  });
  if (error) throw error;
  return data;
}

export async function logout(): Promise<void> {
  const { error, response } = await apiClient.POST("/api/users/logout");
  // 401 means the session had already ended, which is the outcome we want.
  if (error && response.status !== 401) throw error;
}

/**
 * Starts Google sign-in. allauth expects a full-page form POST: it redirects to Google,
 * then back to `callbackUrl` with the session cookie set (or with `?error=` on failure).
 */
export async function redirectToGoogleSignIn(callbackUrl: string): Promise<void> {
  const token = await getCsrfToken();
  const form = document.createElement("form");
  form.method = "POST";
  form.action = `${API_BASE_URL}/_allauth/browser/v1/auth/provider/redirect`;
  const fields = {
    provider: "google",
    process: "login",
    callback_url: callbackUrl,
    csrfmiddlewaretoken: token ?? "",
  };
  for (const [name, value] of Object.entries(fields)) {
    const input = document.createElement("input");
    input.type = "hidden";
    input.name = name;
    input.value = value;
    form.append(input);
  }
  document.body.append(form);
  form.submit();
}
