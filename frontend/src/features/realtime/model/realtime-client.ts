import { reconnectDelay } from "./backoff";
import type { RealtimeConnection, RealtimeEvents, RealtimeEventType } from "./events";

export interface StreamCallbacks {
  onOpen: () => void;
  onEvent: (type: RealtimeEventType, data: unknown) => void;
  /** It failed or ended. Not called after closing it ourselves. */
  onClose: () => void;
}

export interface RealtimeDependencies {
  /** Returns the function that closes the stream. */
  openStream: (callbacks: StreamCallbacks) => () => void;
  /** Whether this person is still signed in. Rejects when it can't be found out. */
  checkSession: (username: string) => Promise<boolean>;
  random?: () => number;
}

type Handler<Type extends RealtimeEventType> = (data: RealtimeEvents[Type]) => void;
/** `isFirst`: the page just loaded, so what it shows is only moments old. */
type CatchUpHandler = (info: { isFirst: boolean }) => void;

/** After this long without a stream, features ask for themselves. */
const DOWN_AFTER_MS = 60_000;
/** A stream that held this long counts as live, and the next failure as a first one. */
const STABLE_AFTER_MS = 10_000;
/** The server says something every 20 seconds. */
const SILENT_AFTER_MS = 65_000;
const WATCH_EVERY_MS = 15_000;

/** Keeps one event stream open for one signed-in person, and passes on what arrives. */
export class RealtimeClient {
  private username: string | null = null;
  private connection: RealtimeConnection = "live";
  private closeStream: (() => void) | null = null;
  private retryTimer: ReturnType<typeof setTimeout> | undefined;
  private downTimer: ReturnType<typeof setTimeout> | undefined;
  private stableTimer: ReturnType<typeof setTimeout> | undefined;
  private watchTimer: ReturnType<typeof setInterval> | undefined;
  private failures = 0;
  private hasOpened = false;
  private lastHeardAt = 0;
  /** Changes with every new plan, so that the answer to an old session check is ignored. */
  private attempt = 0;
  private readonly handlers = new Map<RealtimeEventType, Set<(data: never) => void>>();
  private readonly catchUpHandlers = new Set<CatchUpHandler>();
  private readonly listeners = new Set<() => void>();

  constructor(private readonly deps: RealtimeDependencies) {}

  start(username: string) {
    this.stop();
    this.username = username;
    this.watchTimer = setInterval(() => this.reconnectIfSilent(), WATCH_EVERY_MS);
    this.connect();
  }

  stop() {
    this.username = null;
    this.attempt += 1;
    this.disconnect();
    clearInterval(this.watchTimer);
    clearTimeout(this.downTimer);
    this.downTimer = undefined;
    this.failures = 0;
    this.hasOpened = false;
    this.setConnection("live");
  }

  on<Type extends RealtimeEventType>(type: Type, handler: Handler<Type>): () => void {
    const handlers = this.handlers.get(type) ?? new Set();
    this.handlers.set(type, handlers.add(handler));
    return () => handlers.delete(handler);
  }

  /** Called whenever the stream opens: events from before that moment never arrive. */
  onCatchUp(handler: CatchUpHandler): () => void {
    this.catchUpHandlers.add(handler);
    return () => this.catchUpHandlers.delete(handler);
  }

  subscribe = (listener: () => void): (() => void) => {
    this.listeners.add(listener);
    return () => this.listeners.delete(listener);
  };

  getConnection = (): RealtimeConnection => this.connection;

  /** The tab came to the front. Somebody may have signed out or switched account elsewhere. */
  handleVisible() {
    if (!this.username) return;
    this.reconnectIfSilent();
    if (this.closeStream) void this.deps.checkSession(this.username).catch(() => false);
    else void this.reconnect();
  }

  handleOnline() {
    if (!this.username || this.closeStream || this.connection === "replaced") return;
    this.failures = 0;
    this.scheduleReconnect();
  }

  handleOffline() {
    if (this.closeStream) this.lose();
  }

  private connect() {
    this.disconnect();
    this.lastHeardAt = Date.now();
    this.startDownTimer();
    this.closeStream = this.deps.openStream({
      onOpen: () => this.opened(),
      onEvent: (type, data) => this.receive(type, data),
      onClose: () => this.lose(),
    });
  }

  private opened() {
    this.lastHeardAt = Date.now();
    if (this.connection === "replaced") {
      this.setConnection("live"); // this tab took its place back
      this.startDownTimer();
    }
    // Not before it held: streams that open and drop at once bring next to nothing.
    this.stableTimer = setTimeout(() => this.held(), STABLE_AFTER_MS);
    const isFirst = !this.hasOpened;
    this.hasOpened = true;
    for (const handler of [...this.catchUpHandlers]) handler({ isFirst });
  }

  private held() {
    this.failures = 0;
    clearTimeout(this.downTimer);
    this.downTimer = undefined;
    this.setConnection("live");
  }

  private receive(type: RealtimeEventType, data: unknown) {
    this.lastHeardAt = Date.now();
    for (const handler of [...(this.handlers.get(type) ?? [])]) handler(data as never);
    if (type === "access_changed") this.lose();
    if (type === "replaced") {
      this.disconnect();
      clearTimeout(this.downTimer);
      this.downTimer = undefined;
      this.setConnection("replaced");
    }
  }

  private reconnectIfSilent() {
    if (this.closeStream && Date.now() - this.lastHeardAt > SILENT_AFTER_MS) this.lose();
  }

  private lose() {
    if (!this.username) return;
    this.disconnect();
    this.startDownTimer();
    this.scheduleReconnect();
  }

  private scheduleReconnect() {
    clearTimeout(this.retryTimer);
    const delay = reconnectDelay(this.failures, this.deps.random);
    this.failures += 1;
    this.retryTimer = setTimeout(() => void this.reconnect(), delay);
  }

  /** The stream itself can't say that the session ended, so that is asked first. */
  private async reconnect() {
    const { username } = this;
    if (!username) return;
    clearTimeout(this.retryTimer);
    const attempt = ++this.attempt;
    let isSignedIn: boolean | null = null;
    try {
      isSignedIn = await this.deps.checkSession(username);
    } catch {
      // The API can't be reached.
    }
    if (attempt !== this.attempt || this.closeStream) return;
    if (isSignedIn) this.connect();
    else if (isSignedIn === null) this.scheduleReconnect();
  }

  private disconnect() {
    clearTimeout(this.retryTimer);
    clearTimeout(this.stableTimer);
    this.closeStream?.();
    this.closeStream = null;
  }

  private startDownTimer() {
    if (this.downTimer !== undefined || this.connection !== "live") return;
    this.downTimer = setTimeout(() => this.setConnection("down"), DOWN_AFTER_MS);
  }

  private setConnection(connection: RealtimeConnection) {
    if (connection === this.connection) return;
    this.connection = connection;
    for (const listener of [...this.listeners]) listener();
  }
}
