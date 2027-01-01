import { describe, expect, it } from "vitest";
import { reconnectDelay } from "./backoff";

const shortest = () => 0;
const longest = () => 0.999999;

describe("reconnectDelay", () => {
  it("grows with every failure and stops at 30 seconds", () => {
    expect([0, 1, 2, 3, 4, 50].map((n) => reconnectDelay(n, longest))).toEqual([
      2000, 4000, 8000, 16000, 30000, 30000,
    ]);
  });

  it("never comes back within a second", () => {
    for (const failures of [0, 1, 10, 1000]) {
      expect(reconnectDelay(failures, shortest)).toBeGreaterThanOrEqual(1000);
      expect(reconnectDelay(failures, longest)).toBeLessThanOrEqual(30_000);
    }
  });

  it("spreads people over half of the wait", () => {
    expect(reconnectDelay(4, shortest)).toBe(15_000);
    expect(reconnectDelay(4, () => 0.5)).toBe(22_500);
  });
});
