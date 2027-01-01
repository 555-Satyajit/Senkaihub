import type { components } from "./schema";

/** The API's shared error shape: {code, message, fields}. See backend common/errors.py. */
export interface ApiErrorBody {
  code: string;
  message: string;
  fields?: Record<string, string[]> | null;
  /** Only with `vault_locked`: where the post is and when it opens. */
  vault?: components["schemas"]["VaultLockOut"] | null;
}

export function isApiErrorBody(error: unknown): error is ApiErrorBody {
  return (
    typeof error === "object" &&
    error !== null &&
    typeof (error as ApiErrorBody).code === "string" &&
    typeof (error as ApiErrorBody).message === "string"
  );
}

/** A failed API call, keeping the HTTP status so callers can tell 403 from 404 from 5xx. */
export class ApiRequestError extends Error {
  status: number;
  body: ApiErrorBody | null;

  constructor(status: number, body: unknown) {
    const parsed = isApiErrorBody(body) ? body : null;
    super(parsed?.message ?? `Request failed with status ${status}`);
    this.name = "ApiRequestError";
    this.status = status;
    this.body = parsed;
  }
}
