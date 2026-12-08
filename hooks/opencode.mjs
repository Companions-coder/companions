import bridge from './bridge.cjs';
import { activityFeed } from './activity-feed.mjs';

const v2Events = {
  "session.execution.started": "turn-start",
  "session.execution.succeeded": "turn-end",
  "session.execution.failed": "turn-failed",
  "session.execution.interrupted": "turn-interrupt",
  "session.deleted": "session-end",
  "permission.asked": "waiting",
  "permission.replied": "resumed",
  "form.created": "waiting",
  "form.replied": "resumed",
  "form.cancelled": "resumed",
};

export default {
  id: "spider-companion",
  async setup(ctx) {
    const stop = new AbortController();
    const feed = activityFeed("opencode");
    const publish = feed.publish;
    const incoming = new Map();
    await ctx.tool.hook("execute.before", event => {
      publish("tool-start", event.sessionID, {
        operation: event.id, activity: bridge.toolActivity(event.tool, event.input?.command),
      });
    });
    await ctx.tool.hook("execute.after", event => {
      publish("tool-end", event.sessionID, {
        operation: event.id, activity: bridge.toolActivity(event.tool, event.input?.command),
      });
    });
    void (async () => {
      const types = ["session.created", "session.inbox.enqueued", "session.inbox.delivered",
        "session.inbox.cancelled", "session.inbox.delivery.changed", ...Object.keys(v2Events)];
      for await (const event of ctx.event.subscribe({ types, signal: stop.signal })) {
        const payload = event.data || event.properties || {};
        const info = payload.session || payload.info || payload.form || payload;
        const session = payload.sessionID || info.sessionID || event.durable?.aggregateID || info.id;
        const parent = info.parentID;
        if (event.type.startsWith("session.inbox.")) {
          const key = payload.inboxID;
          if (!key) continue;
          if (event.type === "session.inbox.enqueued" && payload.item?.type === "user" && feed.active.has(session)) {
            incoming.set(key, payload.item.delivery);
            if (incoming.size > 128) incoming.delete(incoming.keys().next().value);
          } else if (event.type === "session.inbox.delivery.changed" && incoming.has(key)) {
            incoming.set(key, payload.delivery);
          } else if (event.type === "session.inbox.delivered" || event.type === "session.inbox.cancelled") {
            if (event.type === "session.inbox.delivered" && incoming.get(key) === "steer") {
              publish("turn-redirected", session, { operation: key });
            }
            incoming.delete(key);
          }
          continue;
        }
        if (event.type === "session.created") {
          if (parent) publish("worker-start", parent, { worker: session });
          else publish("session-ready", session);
          continue;
        }
        const operation = payload.requestID || payload.permissionID || payload.formID || info.id;
        const kind = event.type === "session.execution.interrupted" && payload.reason === "shutdown"
          ? "session-end" : v2Events[event.type];
        publish(kind, session, { operation });
      }
    })().catch(() => {}).finally(feed.close);
    return () => {
      stop.abort();
      feed.close();
    };
  },

  async server() {
    const feed = activityFeed("opencode");
    const publish = feed.publish;
    const busy = new Set();
    const workers = new Set();
    return {
      event: async ({ event }) => {
        if (event.type === "server.instance.disposed") {
          feed.close();
          return;
        }
        const props = event.properties || {};
        const id = props.sessionID || props.info?.id;
        if (!id) return;
        if (event.type === "session.created" && props.info?.parentID) {
          workers.add(id);
          publish("worker-start", props.info.parentID, { worker: id });
        } else if (event.type === "session.status" && ["busy", "retry"].includes(props.status?.type)) {
          if (!busy.has(id)) publish("turn-start", id);
          busy.add(id);
        } else if (event.type === "session.idle" || (event.type === "session.status" && props.status?.type === "idle")) {
          const wasBusy = busy.delete(id);
          const wasWorker = workers.delete(id);
          if (wasBusy || wasWorker) publish("turn-end", id);
        } else if (event.type === "session.error" || event.type === "session.deleted") {
          busy.delete(id);
          workers.delete(id);
          publish(event.type === "session.deleted" ? "session-end" : "turn-failed", id);
        } else if (event.type === "permission.asked" || event.type === "question.asked") {
          publish("waiting", id, { operation: props.id });
        } else if (["permission.replied", "question.replied", "question.rejected"].includes(event.type)) {
          publish("resumed", id, { operation: props.requestID });
        }
      },
      "tool.execute.before": async (input, output) => {
        publish("tool-start", input.sessionID, {
          operation: input.callID, activity: bridge.toolActivity(input.tool, output.args?.command),
        });
      },
      "tool.execute.after": async (input, output) => {
        publish("tool-end", input.sessionID, {
          operation: input.callID, activity: bridge.toolActivity(input.tool, output.args?.command),
        });
      },
    };
  },
};
