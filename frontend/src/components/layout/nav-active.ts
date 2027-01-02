/** Whether a navigation link stands for the page being shown. */
export function isNavItemActive(href: string, pathname: string | null): boolean {
  if (!pathname) return false;
  if (pathname === href) return true;
  if (href === "/feed") return pathname === "/";
  // Chronicles keeps the old /tracker URL active while redirecting.
  if (href === "/chronicles") {
    return pathname.startsWith("/chronicles/") || pathname === "/tracker";
  }
  // A clan's own page and the clan wars belong to the directory's link.
  return href === "/clans" && (pathname.startsWith("/clan/") || pathname === "/wars");
}
