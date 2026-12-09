import createClient, { type Middleware } from "openapi-fetch";
// schema.d.ts is generated from the Django Ninja OpenAPI schema; never edit it by hand:
//   npx openapi-typescript http://localhost:8000/api/openapi.json -o src/lib/api/schema.d.ts
import type { paths } from "./schema";

export const API_BASE_URL = process.env.NEXT_PUBLIC_API_URL || "http://localhost:8000";

const CSRF_COOKIE = "csrftoken";
const SAFE_METHODS = new Set(["GET", "HEAD", "OPTIONS"]);

export const apiClient = createClient<paths>({
  baseUrl: API_BASE_URL,
  credentials: "include", // Sends httpOnly cookies for session auth
  headers: {
    "Content-Type": "application/json",
  },
});

function readCookie(name: string): string | null {
  if (typeof document === "undefined") return null;
  const entry = document.cookie.split("; ").find((c) => c.startsWith(`${name}=`));
  return entry ? decodeURIComponent(entry.slice(name.length + 1)) : null;
}

/** Django's CSRF token. Asks the API to set the cookie first when it is missing. */
export async function getCsrfToken(): Promise<string | null> {
  const existing = readCookie(CSRF_COOKIE);
  if (existing) return existing;
  await apiClient.GET("/api/users/csrf");
  return readCookie(CSRF_COOKIE);
}

/** Headers for hand-written unsafe `fetch` calls (the typed client adds this via middleware). */
export async function csrfHeaders(): Promise<Record<string, string>> {
  const token = await getCsrfToken();
  return token ? { "X-CSRFToken": token } : {};
}

// Django rejects unsafe requests without a matching X-CSRFToken header.
const csrfMiddleware: Middleware = {
  async onRequest({ request }) {
    if (SAFE_METHODS.has(request.method)) return;
    const token = await getCsrfToken();
    if (token) request.headers.set("X-CSRFToken", token);
    return request;
  },
};

apiClient.use(csrfMiddleware);
