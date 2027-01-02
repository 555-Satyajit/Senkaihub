import { expect, it } from "vitest";
import type { DataExport } from "@/features/privacy";
import { dataExportView } from "./data-export";

const NOW = new Date("2027-01-02T12:00:00Z");
const READY: DataExport = {
  id: "e1",
  status: "ready",
  size: 3 * 1024 * 1024,
  created_at: "2027-01-02T10:00:00Z",
  expires_at: "2027-01-09T12:00:00Z",
  next_request_at: "2027-01-03T10:00:00Z",
};

it("offers the file, and a new one only after a day", () => {
  const view = dataExportView(READY, NOW);
  expect(view.status).toBe("Your file is ready (3.0 MB). You can download it until Jan 9, 2027.");
  expect([view.downloadId, view.canRequest]).toEqual(["e1", false]);
  expect(view.wait).toMatch(/Jan 3, 2027/);
  expect(dataExportView(READY, new Date("2027-01-04T00:00:00Z"))).toMatchObject({
    canRequest: true,
    wait: null,
  });
});

it.each([
  [null, true],
  [{ ...READY, status: "pending", next_request_at: null } as const, false],
  [{ ...READY, status: "failed", next_request_at: null } as const, true],
])("%o can be asked for: %s", (latest, canRequest) => {
  const view = dataExportView(latest, NOW);
  expect([view.canRequest, view.downloadId, view.wait]).toEqual([canRequest, null, null]);
});
