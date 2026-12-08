const { createHash, randomUUID } = require("node:crypto");
const { mkdirSync, renameSync, writeFileSync } = require("node:fs");
const os = require("node:os");
const path = require("node:path");

const sourcePattern = /^[a-z][a-z0-9-]{0,31}$/;
const activityNames = new Set(["editing", "checking", "browsing", "researching", "working"]);
const lifecycle = new Map([
  ["SessionStart", "session-ready"], ["SessionEnd", "session-end"],
  ["UserPromptSubmit", "turn-start"], ["Stop", "turn-end"], ["Interrupt", "turn-interrupt"],
  ["StopFailure", "turn-failed"],
  ["PreToolUse", "tool-start"], ["PostToolUse", "tool-end"], ["PostToolUseFailure", "tool-end"],
  ["PermissionRequest", "waiting"],
  ["SubagentStart", "worker-start"], ["SubagentStop", "worker-end"],
]);
const events = new Set([...lifecycle.values(), "resumed", "turn-redirected"]);
const nativeHosts = new Map([["codex", "codex.exe"], ["claude", "claude.exe"]]);
const connectionInterval = 2500;
const connectionTimeout = 12500;
let lastEventTime;
let eventOrder = 0;

function inbox(env = process.env) {
  if (env.SPIDER_COMPANION_INBOX) return path.resolve(env.SPIDER_COMPANION_INBOX);
  const data = env.APPDATA || (process.platform === "darwin"
    ? path.join(os.homedir(), "Library", "Application Support")
    : env.XDG_DATA_HOME || path.join(os.homedir(), ".local", "share"));
  return path.join(data, "Spider Companion", "activity-v1");
}

function hash(value) {
  return createHash("sha256").update(value).digest("hex").slice(0, 24);
}

function id(source, value) {
  return typeof value === "string" && value.length && value.length < 512 ? hash(`${source}:${value}`) : undefined;
}

function toolActivity(tool, subcommand) {
  const name = typeof tool === "string" ? tool.toLowerCase() : "";
  const command = typeof subcommand === "string" ? subcommand.toLowerCase() : "";
  if (/browser|playwright|puppeteer|navigate/.test(name)) return "browsing";
  const localName = name.startsWith("mcp__") ? name.split("__").at(-1) : name;
  if (/^(?:apply_patch|edit|multiedit|write|create_file|replace|notebookedit|edit_file|write_file|write_to_file|replace_file_content|multi_replace_file_content)$/.test(localName)) return "editing";
  if (/^(?:websearch|web_search|search_web|webfetch|web_fetch|grep|glob|read|read_file|find|search|codesearch|view_file|list_dir|grep_search|find_by_name|read_url_content)$/.test(localName)) return "researching";
  if (/^(?:bash|shell|shell_command|exec_command|powershell|terminal|run_command|command_status|send_command_input)$/.test(name)) {
    if (/^\s*(?:rg\b|grep\b|findstr\b|get-content\b|readlink\b|dir\b)/.test(command)) return "researching";
    return "checking";
  }
  return "working";
}

function envelope(source, event, session, extra = {}) {
  if (typeof source !== "string" || !sourcePattern.test(source) || !events.has(event)) return null;
  const sessionId = id(source, session);
  if (!sessionId) return null;
  return {
    v: 1, eventId: randomUUID(), at: Date.now(), source, session: sessionId, event,
    operation: id(source, extra.operation),
    worker: id(source, extra.worker),
    turn: id(source, extra.turn),
    connection: id(source, extra.connection),
    activity: activityNames.has(extra.activity) ? extra.activity : undefined,
  };
}

function fromHook(source, payload, host) {
  const name = payload.hook_event_name;
  const asksUser = source === "codex" && name === "PreToolUse" && payload.tool_name === "request_user_input";
  const event = asksUser ? "waiting" : lifecycle.get(name);
  if (!event) return null;
  const operation = payload.tool_use_id || payload.tool_call_id || payload.call_id;
  const worker = payload.agent_id || payload.subagent_id;
  const activity = event === "tool-start" || event === "tool-end" ? toolActivity(payload.tool_name,
    payload.tool_input?.command || payload.tool_input?.cmd) : undefined;
  // Native hook payloads can contain prompts, full responses, commands, and paths.
  // Keep only the activity, hashed identifiers, and optional local host identity.
  const message = envelope(source, event, payload.session_id, { operation, worker, activity, turn: payload.turn_id });
  if (message && host) message.host = host;
  return message;
}

function writeRecord(folder, name, record, flags) {
  mkdirSync(folder, { recursive: true, mode: 0o700 });
  const temporary = path.join(folder, name + ".tmp");
  writeFileSync(temporary, JSON.stringify(record), { flag: flags, mode: 0o600 });
  renameSync(temporary, path.join(folder, name));
}

function send(message, folder = inbox()) {
  if (!message) return false;
  eventOrder = message.at === lastEventTime ? eventOrder + 1 : 0;
  lastEventTime = message.at;
  // Preserve this producer's event order when multiple records share a timestamp.
  const prefix = eventOrder.toString(16).padStart(8, "0");
  writeRecord(folder, `${message.at}-${prefix}${message.eventId.slice(8)}.json`, message, "wx");
  return true;
}

function pulse(source, connection, closed = false, folder = inbox()) {
  if (typeof source !== "string" || !sourcePattern.test(source)) return false;
  const key = id(source, connection);
  if (!key) return false;
  writeRecord(folder, `lease-${key}.json`, { at: Date.now(), closed: closed === true }, "w");
  return true;
}

module.exports = { connectionInterval, connectionTimeout, envelope, fromHook, inbox, pulse, send, toolActivity };

if (require.main === module) {
  const source = process.argv[2];
  if (nativeHosts.has(source)) {
    let input = "";
    process.stdin.setEncoding("utf8");
    process.stdin.on("data", chunk => {
      if (input.length < 2_000_000) input += chunk;
    });
    process.stdin.on("end", () => {
      try {
        if (input.length >= 2_000_000) return;
        const payload = JSON.parse(input);
        // Codex validates JSON output for these events even for an observer.
        if (source === "codex" && ["Stop", "SubagentStop"].includes(payload.hook_event_name)) process.stdout.write("{}\n");
        const message = fromHook(source, payload);
        const trackHost = message?.event === "turn-start" || message?.event === "worker-start";
        let host;
        if (trackHost) {
          try { host = require("./windows-host.cjs").findHost(nativeHosts.get(source)); } catch {}
        }
        if (host) message.host = host;
        send(message);
      } catch {
        // A desktop observation must never veto or delay a harness action.
      }
    });
    process.stdin.on("error", () => {});
  }
}
