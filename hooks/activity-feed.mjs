import { randomUUID } from "node:crypto";
import bridge from "./bridge.cjs";
import renderer from "./renderer.cjs";

const startsWork = new Set(["turn-start", "tool-start", "worker-start", "waiting"]);
const endsWork = new Set(["turn-end", "turn-interrupt", "turn-failed", "worker-end", "session-end"]);

export function activityFeed(source) {
  const releaseRenderer = renderer.useRenderer();
  const connection = randomUUID();
  const active = new Set();
  let interval;
  let closed = false;

  function pulse(isClosed = false) {
    try { bridge.pulse(source, connection, isClosed); } catch {}
  }

  function publish(event, session, extra) {
    if (!session || closed) return;
    const actor = extra?.worker || session;
    if (startsWork.has(event)) active.add(actor);
    if (endsWork.has(event)) active.delete(actor);
    if (active.size && !interval) {
      pulse();
      interval = setInterval(pulse, bridge.connectionInterval);
      interval.unref?.();
    } else if (!active.size && interval) {
      clearInterval(interval);
      interval = null;
    }
    try { bridge.send(bridge.envelope(source, event, session, { ...extra, connection })); } catch {}
  }

  function close() {
    if (closed) return;
    closed = true;
    clearInterval(interval);
    if (active.size) pulse(true);
    active.clear();
    releaseRenderer();
  }

  return { active, publish, close };
}
