import { NextResponse, type NextRequest } from "next/server";

// Django's session cookie. In production it is scoped to the parent domain
// (DJANGO_COOKIE_DOMAIN), so the frontend's host receives it too.
const SESSION_COOKIE = "sessionid";

/**
 * Optimistic check only: sends visitors with no session cookie to /login before rendering
 * pages that need an account. The API still authorizes every request.
 */
export function proxy(request: NextRequest) {
  if (request.cookies.has(SESSION_COOKIE)) return NextResponse.next();

  const { pathname, search } = request.nextUrl;
  const login = new URL("/login", request.url);
  login.searchParams.set("next", `${pathname}${search}`);
  return NextResponse.redirect(login);
}

export const config = {
  // /profile is your own profile; /profile/[username] stays public.
  matcher: ["/onboarding", "/create-post/:path*", "/profile", "/notifications/:path*"],
};
