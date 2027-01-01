// @vitest-environment happy-dom
import { cleanup, fireEvent, render, screen } from "@testing-library/react";
import { afterEach, expect, it, vi } from "vitest";
import type { PushState } from "../model/push-state";
import { PushControl } from "./PushControl";

afterEach(cleanup);

function show(state: PushState, isBusy = false) {
  const onChange = vi.fn();
  render(<PushControl state={state} isBusy={isBusy} onChange={onChange} />);
  return onChange;
}

it.each([
  ["off", "false", true],
  ["on", "true", false],
] as const)("is a switch that says it is %s", (state, checked, next) => {
  const onChange = show(state);
  const control = screen.getByRole("switch", { name: "Notifications on this device" });
  expect(control.getAttribute("aria-checked")).toBe(checked);
  fireEvent.click(control);
  expect(onChange.mock.calls[0][0]).toBe(next);
});

it("can't be changed again while it is changing", () => {
  const onChange = show("off", true);
  fireEvent.click(screen.getByRole("switch"));
  expect(onChange).not.toHaveBeenCalled();
});

it.each([
  ["needs-install", /Add to Home Screen/],
  ["blocked", /allow notifications for SenkaiHub/],
  ["unsupported", /can't show notifications/],
] as const)("explains itself instead of a switch when %s", (state, text) => {
  show(state);
  expect(screen.queryByRole("switch")).toBeNull();
  expect(screen.getByRole("status").textContent).toMatch(text);
});
