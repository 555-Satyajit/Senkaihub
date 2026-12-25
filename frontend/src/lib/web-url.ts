const MAX_LENGTH = 500;

/** Whether this is a full http(s) link the API could accept. The server also checks the host. */
export function isWebUrl(value: string): boolean {
  if (value.length > MAX_LENGTH || !URL.canParse(value)) return false;
  return ["http:", "https:"].includes(new URL(value).protocol);
}
