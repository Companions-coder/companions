import { mkdirSync, readdirSync, readFileSync, statSync, unlinkSync } from "node:fs";
import path from "node:path";
import bridge from "../hooks/bridge.cjs";
import windowsHost from "../hooks/windows-host.cjs";

const phases = {
  editing: "typing", checking: "checking", browsing: "browsing", researching: "researching", working: "working",
};
const events = new Set([
  "session-ready", "session-end", "turn-start", "turn-end", "turn-interrupt", "turn-failed", "turn-redirected",
  "tool-start", "tool-end", "waiting", "resumed", "worker-start", "worker-end",
]);
const sourcePattern = /^[a-z][a-z0-9-]{0,31}$/;
const idPattern = /^[a-f0-9]{24}$/;
const filenamePattern = /^\d{10,16}-[a-f0-9-]{36}\.json$/i;
const leasePattern = /^lease-[a-f0-9]{24}\.json(?:\.tmp)?$/;
const storageAge = 15 * 60_000;
const animationGrace = 1450;
const disconnectGrace = 8500;
const redirectDuration = 950;
const toolCueDuration = 480;
const maxQueuedCues = 3;

function validHost(host) {
  return host && Number.isInteger(host.pid) && host.pid > 0 && host.pid <= 0xffffffff &&
    typeof host.started === "string" && /^[a-f0-9]{16}$/.test(host.started);
}

export function validEvent(value, now) {
  return Boolean(value?.v === 1 && typeof value.source === "string" && sourcePattern.test(value.source) &&
    typeof value.session === "string" && idPattern.test(value.session) && events.has(value.event) &&
    Number.isFinite(value.at) && value.at >= now - storageAge && value.at <= now + 30_000 &&
    [value.operation, value.worker, value.turn, value.connection]
      .every(id => id === undefined || (typeof id === "string" && idPattern.test(id))) &&
    (value.host === undefined || (["codex", "claude"].includes(value.source) && validHost(value.host))) &&
    (value.activity === undefined || Object.hasOwn(phases, value.activity)));
}

function queueCue(actor, activity) {
  const phase = phases[activity];
  const last = actor.cues.at(-1) || actor.cue?.phase;
  if (!phase || phase === "working" || phase === last) return;
  actor.cues.push(phase);
  if (actor.cues.length > maxQueuedCues) actor.cues.shift();
}

function clearCues(actor) {
  actor.cue = null;
  actor.cues.length = 0;
}

function currentCue(actor, now) {
  if (actor.cue && now < actor.cue.until) return actor.cue.phase;
  if (actor.cue && actor.state === "finished") {
    actor.changed = Math.max(actor.changed, actor.cue.until);
  }
  const phase = actor.cues.shift();
  actor.cue = phase ? { phase, until: now + toolCueDuration } : null;
  return phase;
}

function discardWork(actor) {
  actor.tools.clear();
  actor.done.clear();
  actor.waiting.clear();
  actor.redirectUntil = 0;
}

export class ActivityObserver {
  constructor(folder, clock = Date.now, isHostRunning = windowsHost.isRunning) {
    this.folder = folder;
    this.clock = clock;
    this.isHostRunning = isHostRunning;
    this.sessions = new Map();
    this.sourceCounts = new Map();
    this.nextLeaseCleanup = 0;
  }

  ensure(source, session) {
    const key = `${source}:${session}`;
    if (!this.sessions.has(key)) {
      const number = (this.sourceCounts.get(source) || 0) + 1;
      this.sourceCounts.set(source, number);
      this.sessions.set(key, {
        key, source, session, number, parent: null, state: "idle", at: 0, changed: 0, ended: 0,
        turn: null, connection: null, host: null, redirectUntil: 0,
        tools: new Map(), done: new Set(), waiting: new Set(), cue: null, cues: [],
      });
    }
    return this.sessions.get(key);
  }

  receive(message) {
    const now = this.clock();
    if (!validEvent(message, now)) return false;
    const { source, session, event, worker, operation = "implicit", activity, turn, connection, host, at } = message;
    const parent = this.ensure(source, session);
    const child = worker && worker !== session ? this.ensure(source, worker) : null;
    if (child && (event === "worker-start" || event === "worker-end" || child.parent)) child.parent ||= parent.key;
    const actor = child || parent;
    if (at < actor.ended && event !== "session-ready") return false;
    const startsRun = event === "turn-start" || event === "worker-start";
    if (actor.connection && connection && actor.connection !== connection && !startsRun &&
        (event !== "session-ready" || actor.state === "busy")) return false;
    if (actor.turn && turn && actor.turn !== turn && !startsRun && event !== "worker-end") return false;
    const ended = actor.ended && actor.state !== "busy";
    switch (event) {
      case "session-ready":
        if (actor.state === "disconnected") actor.state = "idle";
        break;
      case "turn-start":
      case "worker-start":
        if (event === "turn-start" && actor.state === "busy" && turn && actor.turn === turn) {
          actor.redirectUntil = now + redirectDuration;
          break;
        }
        actor.state = "busy";
        actor.turn = event === "turn-start" ? turn || null : null;
        actor.host = host || null;
        discardWork(actor);
        clearCues(actor);
        break;
      case "turn-redirected":
        if (actor.state !== "busy") return false;
        actor.redirectUntil = now + redirectDuration;
        break;
      case "tool-start":
        if (ended || actor.done.has(operation)) return false;
        actor.state = "busy";
        actor.tools.set(operation, activity || "working");
        if (!actor.waiting.size) queueCue(actor, activity);
        break;
      case "tool-end": {
        const hasStart = actor.tools.has(operation);
        actor.tools.delete(operation);
        const wasWaiting = actor.waiting.delete(operation) ||
          (!actor.tools.size && actor.waiting.delete("implicit"));
        if (actor.state === "busy" && !actor.waiting.size && (wasWaiting || !hasStart)) queueCue(actor, activity);
        if (operation !== "implicit") actor.done.add(operation);
        if (actor.done.size > 160) actor.done.delete(actor.done.values().next().value);
        break;
      }
      case "waiting":
        if (ended) return false;
        actor.state = "busy";
        actor.waiting.add(operation);
        clearCues(actor);
        break;
      case "resumed":
        if (actor.waiting.delete(operation) && !actor.waiting.size && actor.state === "busy") {
          queueCue(actor, activity);
        }
        break;
      case "turn-interrupt":
      case "turn-failed":
      case "turn-end":
      case "session-end":
      case "worker-end":
        if (event === "session-end") {
          actor.state = actor.state === "busy" ? "disconnected" : actor.state;
        } else if (event === "turn-interrupt" || event === "turn-failed") {
          actor.state = "stopped";
        } else if (actor.state === "busy" || actor.state === "idle") {
          actor.state = "finished";
        }
        actor.ended = at;
        discardWork(actor);
        if (actor.state !== "finished") clearCues(actor);
        break;
    }
    actor.at = Math.max(at, actor.at);
    if (connection) actor.connection = connection;
    actor.changed = now;
    return true;
  }

  readLease(connection, now) {
    const file = path.join(this.folder, `lease-${connection}.json`);
    try {
      if (statSync(file).size > 512) return null;
      const lease = JSON.parse(readFileSync(file, "utf8"));
      if (Number.isFinite(lease?.at) && lease.at <= now + bridge.connectionTimeout) return lease;
    } catch {}
    return null;
  }

  poll() {
    const now = this.clock();
    mkdirSync(this.folder, { recursive: true, mode: 0o700 });
    const files = readdirSync(this.folder);
    for (const file of files.filter(file => filenamePattern.test(file)).sort().slice(0, 256)) {
      const target = path.join(this.folder, file);
      try {
        if (statSync(target).size <= 2048) this.receive(JSON.parse(readFileSync(target, "utf8")));
      } catch {
        // A deleted or partial event can be ignored. The writer publishes atomically.
      }
      try { unlinkSync(target); } catch {}
    }
    const leases = new Map();
    const hosts = new Map();
    for (const [key, actor] of this.sessions) {
      if (actor.state === "busy" && (actor.connection || actor.host)) {
        if (actor.host) {
          const hostKey = `${actor.host.pid}:${actor.host.started}`;
          if (!hosts.has(hostKey)) hosts.set(hostKey, this.isHostRunning(actor.host));
          if (hosts.get(hostKey) !== false) continue;
        } else {
          if (!leases.has(actor.connection)) leases.set(actor.connection, this.readLease(actor.connection, now));
          const lease = leases.get(actor.connection);
          const closed = lease?.closed === true && lease.at >= actor.at;
          if (!closed && now - Math.max(actor.at, lease?.at || 0) <= bridge.connectionTimeout) continue;
        }
        actor.state = "disconnected";
        actor.ended = actor.at;
        actor.changed = now;
        discardWork(actor);
        clearCues(actor);
      }
      if (now - Math.max(actor.at, actor.changed) > storageAge) this.sessions.delete(key);
    }
    if (now >= this.nextLeaseCleanup) {
      for (const file of files.filter(file => leasePattern.test(file))) {
        const target = path.join(this.folder, file);
        try {
          if (now - statSync(target).mtimeMs > storageAge) unlinkSync(target);
        } catch {}
      }
      this.nextLeaseCleanup = now + 60000;
    }
  }

  snapshot() {
    const now = this.clock();
    return [...this.sessions.values()].map(actor => {
      const busy = actor.state === "busy";
      const waiting = actor.waiting.size > 0;
      const redirected = busy && now < actor.redirectUntil;
      const cue = waiting || redirected ? null : currentCue(actor, now);
      const recent = now - actor.changed <= (actor.state === "disconnected" ? disconnectGrace : animationGrace);
      const activity = [...actor.tools.values()].at(-1);
      const phase = waiting ? "needs_input" : redirected ? "redirected" : cue || (
        busy ? phases[activity] || "working" : recent ? actor.state : "idle"
      );
      return {
        key: actor.key, source: actor.source, number: actor.number, parent: actor.parent, busy,
        recent: Boolean(cue) || (recent && phase !== "idle"), waiting, phase,
      };
    });
  }
}
