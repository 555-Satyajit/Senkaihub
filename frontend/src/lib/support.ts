/** A placeholder until the real address is given. The legal texts in docs/legal name it too. */
export const SUPPORT_EMAIL = "support@senkaihub.com";

/** Opens an email to us with the subject filled in. */
export function supportMailto(subject: string): string {
  return `mailto:${SUPPORT_EMAIL}?subject=${encodeURIComponent(subject)}`;
}
