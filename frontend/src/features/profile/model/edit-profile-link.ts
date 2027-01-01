const EDIT_PARAM = "edit";

/** The own profile with the edit dialog open. */
export const EDIT_PROFILE_PATH = `/profile?${EDIT_PARAM}=1`;

export function isEditLink(params: { has: (name: string) => boolean }): boolean {
  return params.has(EDIT_PARAM);
}

/** The same address without the parameter that opens the dialog. */
export function withoutEditParam(href: string): string {
  const url = new URL(href);
  url.searchParams.delete(EDIT_PARAM);
  return `${url.pathname}${url.search}${url.hash}`;
}
