export type AvailabilityReason = "invalid" | "not_allowed" | "taken";

export type AvailabilityStatus = "idle" | "checking" | "available" | "unavailable" | "error";

export interface AvailabilityState {
  status: AvailabilityStatus;
  message: string | null;
}

const REASON_MESSAGES: Record<AvailabilityReason, string> = {
  invalid: "Use 3-24 letters, numbers, or underscores.",
  not_allowed: "That username isn't allowed. Try another.",
  taken: "That username is taken. Try another.",
};

interface AvailabilityInput {
  wellFormed: boolean;
  pending: boolean;
  isError: boolean;
  result?: { available: boolean; reason?: AvailabilityReason | null };
}

/** Turns the debounced availability lookup into one status and message for the UI. */
export function describeAvailability(input: AvailabilityInput): AvailabilityState {
  // Malformed names get the form's own validation message instead.
  if (!input.wellFormed) return { status: "idle", message: null };
  if (input.pending) return { status: "checking", message: "Checking availability…" };
  if (input.isError) return { status: "error", message: "Couldn't check this username right now." };
  if (!input.result) return { status: "idle", message: null };
  if (input.result.available) return { status: "available", message: "Username is available." };
  const reason = input.result.reason ?? "taken";
  return { status: "unavailable", message: REASON_MESSAGES[reason] };
}
