import { existsSync, mkdirSync, readFileSync, writeFileSync, renameSync } from "node:fs";
import path from "node:path";
import { fileURLToPath } from "node:url";

const bridgeFile = fileURLToPath(new URL("../hooks/bridge.cjs", import.meta.url));
const pluginFile = new URL("../hooks/opencode.mjs", import.meta.url);
const marker = "Spider Companion local activity";
const common = ["SessionStart", "SessionEnd", "UserPromptSubmit", "PreToolUse", "PostToolUse",
  "PermissionRequest", "SubagentStart", "SubagentStop", "Stop"];
const supported = ["opencode", "omp", "codex", "claude"];
const project = path.resolve(process.env.SPIDER_COMPANION_PROJECT || process.cwd());
const selected = process.argv.slice(2);
const sources = selected.length ? selected : ["opencode", "omp"];

function write(filename, body) {
  mkdirSync(path.dirname(filename), { recursive: true });
  const temporary = filename + ".spider.tmp";
  writeFileSync(temporary, body, "utf8");
  renameSync(temporary, filename);
}

function readConfig(file) {
  const config = existsSync(file) ? JSON.parse(readFileSync(file, "utf8").replace(/^\uFEFF/, "")) : {};
  if (!config || typeof config !== "object" || Array.isArray(config)) throw new Error("Expected a native hook configuration object.");
  return config;
}

function register(file, source, extra) {
  const config = readConfig(file);
  config.hooks ||= {};
  const command = `node "${bridgeFile.replaceAll("\\", "/")}" ${source}`;
  for (const event of [...common, ...extra]) {
    const rules = config.hooks[event] || [];
    const preserved = rules.flatMap(rule => {
      if (!rule.hooks?.some(hook => hook.statusMessage === marker &&
        hook.command?.includes("/hooks/bridge.cjs"))) return [rule];
      const hooks = rule.hooks.filter(hook => hook.statusMessage !== marker ||
        !hook.command?.includes("/hooks/bridge.cjs"));
      return hooks.length ? [{ ...rule, hooks }] : [];
    });
    const timeout = source === "codex" && ["SessionEnd", "Interrupt"].includes(event) ? 2 : 5;
    config.hooks[event] = [...preserved, {
      hooks: [{ type: "command", command, timeout, statusMessage: marker }],
    }];
  }
  write(file, JSON.stringify(config, null, 2) + "\n");
}

if (sources.some(source => !supported.includes(source))) {
  throw new Error("Choose opencode, omp, codex, or claude.");
}
for (const source of new Set(sources)) {
  if (source === "codex") {
    register(path.join(project, ".codex", "hooks.json"), source, ["Interrupt"]);
  } else if (source === "claude") {
    register(path.join(project, ".claude", "settings.local.json"), source, ["PostToolUseFailure", "StopFailure"]);
  } else if (source === "omp") {
    const plugin = path.join(project, ".omp", "extensions", "spider-companion.js");
    const header = "// Spider Companion local activity\n";
    if (existsSync(plugin) && !readFileSync(plugin, "utf8").startsWith(header)) {
      throw new Error("The OMP extension path is occupied by an existing file.");
    }
    const entry = new URL("../hooks/omp.mjs", import.meta.url);
    write(plugin, header + `export { default } from ${JSON.stringify(entry.href)};\n`);
  } else {
    const plugin = path.join(project, ".opencode", "plugins", "spider-companion.js");
    const header = "// Spider Companion local activity\n";
    if (existsSync(plugin) && !readFileSync(plugin, "utf8").startsWith(header)) {
      throw new Error("The OpenCode plugin path is occupied by an existing file.");
    }
    write(plugin, header + `export { default } from ${JSON.stringify(pluginFile.href)};\n`);
  }
  console.log(`${source} attached for ${project}`);
}
