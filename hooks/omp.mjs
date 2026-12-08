import bridge from "./bridge.cjs";
import { activityFeed } from "./activity-feed.mjs";

export default function spiderCompanion(pi) {
  const { publish, close } = activityFeed("omp");
  let previousSession;
  const session = ctx => ctx.sessionManager.getSessionId();
  const ready = (_, ctx) => {
    const next = session(ctx);
    if (previousSession && previousSession !== next) publish("session-end", previousSession);
    previousSession = next;
    publish("session-ready", next);
  };

  pi.on("session_start", ready);
  pi.on("session_switch", ready);
  pi.on("session_branch", ready);
  pi.on("session_shutdown", () => close());
  pi.on("agent_start", (_, ctx) => publish("turn-start", session(ctx)));
  pi.on("agent_end", (event, ctx) => {
    if (event.willContinue || event.awaitingAsyncWork) return;
    const outcome = event.messages?.findLast(message => message.role === "assistant")?.stopReason;
    const kind = outcome === "aborted" ? "turn-interrupt" : outcome === "error" ? "turn-failed" : "turn-end";
    publish(kind, session(ctx));
  });
  pi.on("tool_approval_requested", event => publish("waiting", event.sessionId, { operation: event.toolCallId }));
  pi.on("tool_approval_resolved", event => publish("resumed", event.sessionId, {
    operation: event.toolCallId,
    activity: event.approved ? bridge.toolActivity(event.toolName) : undefined,
  }));
  pi.on("tool_execution_start", (event, ctx) => publish("tool-start", session(ctx), {
    operation: event.toolCallId, activity: bridge.toolActivity(event.toolName, event.args?.command),
  }));
  pi.on("tool_execution_end", (event, ctx) => publish("tool-end", session(ctx), {
    operation: event.toolCallId, activity: bridge.toolActivity(event.toolName),
  }));
}
