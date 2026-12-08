import assert from "node:assert/strict";
import { mkdtempSync, readFileSync, readdirSync, rmSync } from "node:fs";
import os from "node:os";
import path from "node:path";
import { spawnSync } from "node:child_process";
import { test } from "node:test";
import { ActivityObserver } from "../app/activity.mjs";
import bridge from "../hooks/bridge.cjs";
import { register as registerClaudeMod } from "../hooks/claude-interrupt-mod/hooks/register.mjs";

test("the native command bridge outputs a passive Codex result and writes only activity metadata", t => {
  const directory = mkdtempSync(path.join(os.tmpdir(), "spider-bridge-"));
  t.after(() => rmSync(directory, { recursive: true, force: true }));
  const child = spawnSync(process.execPath, ["hooks/bridge.cjs", "codex"], {
    input: JSON.stringify({
      session_id: "private session", hook_event_name: "Stop",
      last_assistant_message: "private reply", cwd: "private folder",
    }),
    env: { ...process.env, SPIDER_COMPANION_INBOX: directory },
    encoding: "utf8",
  });
  assert.equal(child.status, 0, child.stderr);
  assert.deepEqual(JSON.parse(child.stdout), {});
  const [eventFile] = readdirSync(directory);
  const contents = readFileSync(path.join(directory, eventFile), "utf8");
  assert.doesNotMatch(contents, /private/i);
  assert.deepEqual(Object.keys(JSON.parse(contents)).sort(),
    ["at", "event", "eventId", "session", "source", "v"]);
  const observer = new ActivityObserver(directory);
  observer.poll();
  assert.equal(observer.snapshot()[0].phase, "finished");
  assert.deepEqual(readdirSync(directory), []);
});

test("activities and approvals remain attached to the correct concurrent run", () => {
  const observer = new ActivityObserver("");
  const publish = (harness, kind, id, extra) => observer.receive(bridge.envelope(harness, kind, id, extra));
  publish("codex", "turn-start", "primary");
  publish("claude", "turn-start", "other");
  publish("codex", "tool-start", "primary", { operation: "edit", activity: "editing" });
  publish("claude", "tool-start", "other", { operation: "search", activity: "researching" });
  assert.deepEqual(observer.snapshot().map(entry => entry.phase), ["typing", "researching"]);
  publish("codex", "waiting", "primary", { operation: "edit" });
  publish("codex", "tool-end", "primary", { operation: "unrelated" });
  assert.equal(observer.snapshot()[0].phase, "needs_input");
  publish("codex", "tool-end", "primary", { operation: "edit" });
  publish("codex", "tool-start", "primary", { operation: "test", activity: "checking" });
  assert.deepEqual(observer.snapshot().map(entry => entry.phase), ["checking", "researching"]);
});

test("a fast OMP approval and file edit keep both animation cues in chronological order", t => {
  const directory = mkdtempSync(path.join(os.tmpdir(), "spider-omp-approval-"));
  t.after(() => rmSync(directory, { recursive: true, force: true }));
  let now = Date.now();
  const observer = new ActivityObserver(directory, () => now);
  const publish = (event, extra) => bridge.send({ ...bridge.envelope("omp", event, "session", extra), at: now }, directory);
  const edit = { operation: "edit", activity: "editing" };
  publish("turn-start");
  publish("tool-start", edit);
  publish("waiting", edit);
  observer.poll();
  assert.equal(observer.snapshot()[0].phase, "needs_input");
  now += 200;
  publish("resumed", edit);
  publish("tool-end", edit);
  publish("turn-end");
  observer.poll();
  assert.equal(observer.snapshot()[0].phase, "typing");
  now += 650;
  assert.equal(observer.snapshot()[0].phase, "finished");
});

test("a worker links to its parent and a failure or late completion does not look successful", () => {
  const observer = new ActivityObserver("");
  const publish = (event, session, extra) => observer.receive(bridge.envelope("opencode", event, session, extra));
  publish("turn-start", "parent");
  publish("worker-start", "parent", { worker: "child" });
  publish("tool-start", "child", { operation: "browser", activity: "browsing" });
  let [parent, worker] = observer.snapshot();
  assert.equal(worker.parent, parent.key);
  assert.equal(worker.phase, "browsing");
  publish("turn-interrupt", "parent");
  publish("turn-end", "parent");
  publish("tool-start", "parent", { operation: "late", activity: "editing" });
  publish("turn-failed", "child");
  publish("session-end", "child");
  [parent, worker] = observer.snapshot();
  assert.equal(parent.phase, "stopped");
  assert.equal(worker.phase, "stopped");
});

test("a Claude API failure ends its run without exposing the error message", () => {
  const observer = new ActivityObserver("");
  const hook = (name, extra) => bridge.fromHook("claude", { session_id: "chat", hook_event_name: name, ...extra });
  observer.receive(hook("UserPromptSubmit"));
  const failed = hook("StopFailure", { error: "invalid_request", error_details: "private error details" });
  assert.equal(failed.event, "turn-failed");
  assert.doesNotMatch(JSON.stringify(failed), /private error details/);
  observer.receive(failed);
  observer.receive(hook("SessionEnd"));
  assert.equal(observer.snapshot()[0].phase, "stopped");
});

test("the Claude mod reports native cancellation on the same run as the settings hooks", async () => {
  let handle;
  registerClaudeMod((event, handler) => {
    assert.equal(event, "turn.complete");
    handle = handler;
  });
  const observer = new ActivityObserver("");
  observer.receive(bridge.envelope("claude", "turn-start", "private session"));
  let staged;
  const api = {
    session: { id: async () => "private session" },
    env: { get: async name => name === "APPDATA" ? "C:/Local" : undefined },
    fs: {
      write: async (path, data) => { staged = { path, data }; },
      rename: async (from, to) => {
        assert.equal(from, to + ".tmp");
        assert.equal(staged.path, from);
        assert.doesNotMatch(staged.data, /private/);
        observer.receive(JSON.parse(staged.data));
      },
    },
  };
  const forward = event => event.answer;
  const finished = { isAborted: false, answer: "private answer" };
  assert.equal(await handle(api, finished, forward), finished.answer);
  assert.equal(staged, undefined);
  assert.equal(await handle(api, { ...finished, isAborted: true }, forward), finished.answer);
  assert.deepEqual(observer.snapshot().map(run => run.phase), ["stopped"]);
});

test("short edits and checks collected in one poll each get screen time before completion", () => {
  let now = Date.now();
  const observer = new ActivityObserver("", () => now);
  const record = (event, activity) => observer.receive({
    ...bridge.envelope("opencode", event, "session", { operation: activity, activity }), at: now,
  });
  record("turn-start");
  record("tool-start", "editing");
  record("tool-end", "editing");
  record("tool-start", "checking");
  record("tool-end", "checking");
  record("turn-end");
  assert.equal(observer.snapshot()[0].phase, "typing");
  now += 550;
  assert.equal(observer.snapshot()[0].phase, "checking");
  now += 550;
  assert.equal(observer.snapshot()[0].phase, "finished");
  now += 1500;
  assert.equal(observer.snapshot()[0].phase, "idle");
});

test("an approval and an interruption take precedence over queued animations", () => {
  const observer = new ActivityObserver("");
  const record = (event, extra) => observer.receive(bridge.envelope("opencode", event, "session", extra));
  record("turn-start");
  record("tool-start", { operation: "edit", activity: "editing" });
  record("tool-start", { operation: "check", activity: "checking" });
  assert.equal(observer.snapshot()[0].phase, "typing");
  record("waiting", { operation: "approval" });
  assert.equal(observer.snapshot()[0].phase, "needs_input");
  record("resumed", { operation: "approval" });
  assert.equal(observer.snapshot()[0].phase, "checking");
  record("turn-interrupt");
  assert.equal(observer.snapshot()[0].phase, "stopped");
  record("turn-start");
  assert.equal(observer.snapshot()[0].phase, "working");
});

test("a redirection shows a short reaction and preserves the tool already running", () => {
  let now = Date.now();
  const observer = new ActivityObserver("", () => now);
  const record = (event, extra) => observer.receive({
    ...bridge.envelope("opencode", event, "chat", extra), at: now,
  });
  record("turn-start");
  record("tool-start", { operation: "command", activity: "checking" });
  assert.equal(observer.snapshot()[0].phase, "checking");
  record("turn-redirected");
  assert.equal(observer.snapshot()[0].phase, "redirected");
  now += 1000;
  assert.equal(observer.snapshot()[0].phase, "checking");
  record("turn-interrupt");
  record("turn-redirected");
  assert.equal(observer.snapshot()[0].phase, "stopped");
});

test("a Codex prompt inside the same active turn preserves the original tool", () => {
  const observer = new ActivityObserver("");
  const record = (event, extra) => observer.receive(bridge.fromHook("codex", {
    session_id: "session", turn_id: "private turn id", hook_event_name: event, ...extra,
  }));
  record("UserPromptSubmit");
  record("PreToolUse", { tool_name: "edit", tool_use_id: "edit" });
  record("UserPromptSubmit");
  assert.equal(observer.snapshot()[0].phase, "redirected");
  record("PostToolUse", { tool_name: "edit", tool_use_id: "edit" });
  record("Stop");
  assert.equal(observer.snapshot()[0].phase, "typing");
});

test("a native Codex question waits for its matching answer without publishing the question", () => {
  const observer = new ActivityObserver("");
  const hook = (event, tool, operation) => bridge.fromHook("codex", {
    hook_event_name: event, session_id: "session", turn_id: "turn", tool_name: tool, tool_use_id: operation,
    tool_input: { questions: [{ question: "Private question" }] },
  });
  observer.receive(hook("UserPromptSubmit"));
  const question = hook("PreToolUse", "request_user_input", "question");
  assert.doesNotMatch(JSON.stringify(question), /Private question/);
  observer.receive(question);
  observer.receive(hook("PostToolUse", "Bash", "other"));
  assert.equal(observer.snapshot()[0].phase, "needs_input");
  observer.receive(hook("PostToolUse", "request_user_input", "question"));
  assert.equal(observer.snapshot()[0].phase, "working");
});

test("a late Codex stop from the previous turn cannot complete the current turn", () => {
  const observer = new ActivityObserver("");
  const record = (event, turn) => observer.receive(bridge.fromHook("codex", {
    session_id: "session", turn_id: turn, hook_event_name: event,
  }));
  record("UserPromptSubmit", "first");
  record("UserPromptSubmit", "second");
  assert.equal(record("Stop", "first"), false);
  assert.equal(observer.snapshot()[0].phase, "working");
  assert.equal(record("Stop", "second"), true);
  assert.equal(observer.snapshot()[0].phase, "finished");
});

test("Codex announces a worker before its first prompt in the same turn", () => {
  const observer = new ActivityObserver("");
  const publish = (event, extra) => observer.receive(bridge.fromHook("codex", {
    hook_event_name: event, session_id: "parent", turn_id: "worker-turn", agent_id: "worker", ...extra,
  }));
  publish("SubagentStart");
  publish("UserPromptSubmit");
  publish("PreToolUse", { tool_name: "Bash", tool_use_id: "read", tool_input: { command: "Get-Content probe.txt" } });
  const [parent, worker] = observer.snapshot();
  assert.equal(worker.parent, parent.key);
  assert.equal(worker.phase, "researching");
});

test("a stale or closed OpenCode lease disconnects only its work and a new turn can reconnect", t => {
  const directory = mkdtempSync(path.join(os.tmpdir(), "spider-lease-"));
  t.after(() => rmSync(directory, { recursive: true, force: true }));
  let now = Date.now();
  const observer = new ActivityObserver(directory, () => now);
  const record = (event, session, connection) => observer.receive({
    ...bridge.envelope("opencode", event, session, { connection }), at: now,
  });
  bridge.pulse("opencode", "stream-a", false, directory);
  record("turn-start", "chat-a", "stream-a");
  observer.poll();
  assert.equal(observer.snapshot()[0].phase, "working");
  now += bridge.connectionTimeout + 100;
  record("turn-start", "chat-b", "stream-b");
  observer.poll();
  assert.deepEqual(observer.snapshot().map(entry => entry.phase), ["disconnected", "working"]);
  record("turn-end", "chat-a", "stream-a");
  record("turn-start", "chat-a", "replacement");
  assert.equal(observer.snapshot()[0].phase, "working");
  record("turn-end", "chat-a", "stream-a");
  assert.equal(observer.snapshot()[0].phase, "working");

  now = Date.now();
  bridge.pulse("opencode", "stream-c", false, directory);
  record("turn-start", "chat-c", "stream-c");
  bridge.pulse("opencode", "stream-c", true, directory);
  observer.poll();
  assert.equal(observer.snapshot().at(-1).phase, "disconnected");
});

test("a Windows Codex process exit disconnects its runs without affecting other Codex processes", t => {
  const directory = mkdtempSync(path.join(os.tmpdir(), "spider-host-"));
  t.after(() => rmSync(directory, { recursive: true, force: true }));
  const old = { pid: 101, started: "1122334455667788" };
  const unrelated = { pid: 102, started: old.started };
  const replacement = { pid: old.pid, started: "1122334455667789" };
  const live = new Map([[old.pid, old.started], [unrelated.pid, unrelated.started]]);
  let now = Date.now();
  const observer = new ActivityObserver(directory, () => now, host => live.get(host.pid) === host.started);
  const start = (session, turn, host) => observer.receive({
    ...bridge.fromHook("codex", {
      session_id: session, turn_id: turn, hook_event_name: "UserPromptSubmit",
    }, host), at: now,
  });
  start("first", "one", old);
  start("other", "other", unrelated);
  now += 60_000;
  observer.poll();
  assert.deepEqual(observer.snapshot().map(actor => actor.phase), ["working", "working"]);
  live.set(replacement.pid, replacement.started);
  observer.poll();
  assert.deepEqual(observer.snapshot().map(actor => actor.phase), ["disconnected", "working"]);
  start("first", "two", replacement);
  observer.poll();
  assert.deepEqual(observer.snapshot().map(actor => actor.phase), ["working", "working"]);
});
