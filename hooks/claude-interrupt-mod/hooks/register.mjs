export function register(on) {
  on("turn.complete", async ($, event, next) => {
    if (event.isAborted && event.agentId === undefined) {
      try {
        const at = Date.now();
        const session = await $.session.id();
        const folder = await $.env.get("SPIDER_COMPANION_INBOX");
        const appData = folder ? undefined : await $.env.get("APPDATA");
        if (typeof session === "string" && session.length && (folder || appData)) {
          const digest = await crypto.subtle.digest("SHA-256", new TextEncoder().encode(`claude:${session}`));
          const sessionId = Array.from(new Uint8Array(digest, 0, 12), byte => byte.toString(16).padStart(2, "0")).join("");
          const eventId = crypto.randomUUID();
          const target = `${folder || `${appData}/Spider Companion/activity-v1`}/${at}-${eventId}.json`;
          await $.fs.write(target + ".tmp", JSON.stringify({
            v: 1, eventId, at, source: "claude", session: sessionId, event: "turn-interrupt",
          }));
          await $.fs.rename(target + ".tmp", target);
        }
      } catch {
        // The desktop overlay is optional and never changes how the turn ends.
      }
    }
    return next(event);
  });
}
