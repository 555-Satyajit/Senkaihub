import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";
import { RealtimeClient, type StreamCallbacks } from "./realtime-client";

function setUp() {
  const streams: (StreamCallbacks & { isClosed: boolean })[] = [];
  const checkSession = vi.fn(async () => true);
  const client = new RealtimeClient({
    openStream: (callbacks) => {
      const stream = { ...callbacks, isClosed: false };
      streams.push(stream);
      return () => (stream.isClosed = true);
    },
    checkSession,
    random: () => 0.5,
  });
  const catchUps: boolean[] = [];
  client.onCatchUp(({ isFirst }) => catchUps.push(isFirst));
  return { client, streams, checkSession, catchUps, last: () => streams[streams.length - 1] };
}

beforeEach(() => void vi.useFakeTimers());
afterEach(() => void vi.useRealTimers());

describe("RealtimeClient", () => {
  it("passes events on, and says when to catch up", async () => {
    const { client, streams, last, catchUps } = setUp();
    const ids: number[] = [];
    const off = client.on("notification.created", ({ id }) => ids.push(id));
    client.start("rin");
    last().onOpen();
    last().onEvent("notification.created", { id: 4, kind: "like" });
    last().onClose();
    await vi.advanceTimersByTimeAsync(2_000);
    expect(streams).toHaveLength(2);
    last().onOpen();
    off();
    last().onEvent("notification.created", { id: 5, kind: "like" });
    expect(ids).toEqual([4]);
    expect(catchUps).toEqual([true, false]);
  });

  it("waits longer each time, and starts over after a stream that held", async () => {
    const { client, streams, last } = setUp();
    client.start("rin");
    last().onClose();
    await vi.advanceTimersByTimeAsync(1_500);
    last().onClose();
    await vi.advanceTimersByTimeAsync(2_900);
    expect(streams).toHaveLength(2);
    await vi.advanceTimersByTimeAsync(100);
    expect(streams).toHaveLength(3);
    last().onOpen();
    await vi.advanceTimersByTimeAsync(10_000);
    last().onClose();
    await vi.advanceTimersByTimeAsync(1_500);
    expect(streams).toHaveLength(4);
  });

  it("stops for good once the session ended, but not when the server can't be asked", async () => {
    const { client, streams, last, checkSession } = setUp();
    client.start("rin");
    checkSession.mockRejectedValueOnce(new TypeError("offline"));
    last().onClose();
    await vi.advanceTimersByTimeAsync(5_000);
    expect(streams).toHaveLength(2);
    checkSession.mockResolvedValue(false);
    last().onClose();
    await vi.advanceTimersByTimeAsync(600_000);
    expect(streams).toHaveLength(2);
  });

  it("is down after a minute, and live when it opens again", async () => {
    const { client, last, checkSession } = setUp();
    client.start("rin");
    last().onOpen();
    checkSession.mockRejectedValue(new TypeError("offline"));
    last().onClose();
    await vi.advanceTimersByTimeAsync(59_000);
    expect(client.getConnection()).toBe("live");
    await vi.advanceTimersByTimeAsync(1_000);
    expect(client.getConnection()).toBe("down");
    checkSession.mockResolvedValue(true);
    client.handleOnline();
    await vi.advanceTimersByTimeAsync(2_000);
    last().onOpen();
    await vi.advanceTimersByTimeAsync(10_000);
    expect(client.getConnection()).toBe("live");
  });

  it("is down when streams open but drop straight away", async () => {
    const { client, last, streams } = setUp();
    client.start("rin");
    last().onOpen();
    last().onClose();
    let opened = streams.length;
    for (let second = 0; second < 60; second++) {
      await vi.advanceTimersByTimeAsync(1_000);
      if (streams.length === opened) continue;
      opened = streams.length;
      last().onOpen();
      last().onClose();
    }
    expect(opened).toBeGreaterThan(2);
    expect(client.getConnection()).toBe("down");
  });

  it("notices a connection that died without a word", async () => {
    const { client, streams, last } = setUp();
    client.start("rin");
    last().onOpen();
    for (let i = 0; i < 10; i++) {
      await vi.advanceTimersByTimeAsync(20_000);
      last().onEvent("ping", {});
    }
    expect(streams).toHaveLength(1);
    await vi.advanceTimersByTimeAsync(90_000);
    expect(streams[0].isClosed).toBe(true);
    expect(streams.length).toBeGreaterThan(1);
  });

  it("gives way to a newer tab until this one comes to the front", async () => {
    const { client, streams, last } = setUp();
    client.start("rin");
    last().onOpen();
    last().onEvent("replaced", {});
    expect(client.getConnection()).toBe("replaced");
    client.handleOnline();
    await vi.advanceTimersByTimeAsync(600_000);
    expect(streams).toHaveLength(1);
    client.handleVisible();
    await vi.advanceTimersByTimeAsync(0);
    expect(streams).toHaveLength(2);
    last().onOpen();
    await vi.advanceTimersByTimeAsync(10_000);
    expect(client.getConnection()).toBe("live");
  });

  it("opens a new stream after a change of clan, so the old one's events stop", async () => {
    const { client, streams, last } = setUp();
    client.start("rin");
    last().onOpen();
    last().onEvent("access_changed", {});
    expect(streams[0].isClosed).toBe(true);
    await vi.advanceTimersByTimeAsync(2_000);
    expect(streams).toHaveLength(2);
  });

  it("closes on sign-out, also while a session check is under way", async () => {
    const { client, streams, last, checkSession } = setUp();
    client.start("rin");
    let answer: (isSignedIn: boolean) => void = () => undefined;
    checkSession.mockImplementationOnce(() => new Promise((resolve) => (answer = resolve)));
    last().onClose();
    await vi.advanceTimersByTimeAsync(2_000);
    client.stop();
    answer(true);
    await vi.advanceTimersByTimeAsync(60_000);
    expect(streams).toHaveLength(1);
  });
});
