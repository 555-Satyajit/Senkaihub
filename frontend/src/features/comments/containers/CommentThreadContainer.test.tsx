// @vitest-environment happy-dom
import { cleanup, fireEvent, render, screen } from "@testing-library/react";
import { afterEach, expect, it, vi } from "vitest";
import { Toaster } from "@/components/ui/toast";
import { QueryProvider } from "@/providers/query-provider";
import { CommentThreadContainer } from "./CommentThreadContainer";

const server = vi.hoisted(() => {
  const state = { reports: [] as unknown[] };
  vi.stubGlobal("fetch", async (input: RequestInfo | URL) => {
    const request = input instanceof Request ? input : new Request(input);
    const { pathname } = new URL(request.url);
    if (pathname === "/api/users/me") return Response.json({ username: "me" });
    if (pathname === "/api/moderation/comment-reports") {
      state.reports.push(await request.json());
      return Response.json({ id: 1 }, { status: 201 });
    }
    return Response.json({
      items: [
        {
          id: 7,
          author: { id: 2, username: "aki", display_name: "", avatar_url: "" },
          content: "rude words",
          created_at: "2027-01-01T00:00:00Z",
          like_count: 0,
          reply_count: 0,
          reply_to: null,
          replies: [],
        },
      ],
      next_cursor: null,
    });
  });
  return state;
});

afterEach(cleanup);

it("sends a report about a comment", async () => {
  document.cookie = "csrftoken=token";
  render(
    <QueryProvider>
      <Toaster />
      <CommentThreadContainer postId="p1" currentUsername="me" />
    </QueryProvider>,
  );
  fireEvent.click(await screen.findByRole("button", { name: "More options" }));
  fireEvent.click(await screen.findByRole("menuitem", { name: "Report" }));
  fireEvent.click(await screen.findByRole("radio", { name: "Harassment" }));
  fireEvent.click(screen.getByRole("button", { name: "Send report" }));
  expect(await screen.findByText("Thanks — our team will review it.")).toBeTruthy();
  expect(server.reports).toEqual([{ comment_id: 7, reason: "harassment", note: "" }]);
});
