const { spawn } = require("node:child_process");
const { randomUUID } = require("node:crypto");
const { existsSync, mkdirSync, readdirSync, statSync, unlinkSync, writeFileSync } = require("node:fs");
const path = require("node:path");
const bridge = require("./bridge.cjs");

const leaseName = /^[a-f0-9-]{36}\.lease$/;
const windowsEnvironment = new Set([
  "APPDATA", "LOCALAPPDATA", "SYSTEMROOT", "WINDIR", "PATH", "PATHEXT", "TEMP", "TMP", "USERPROFILE",
  "PROGRAMFILES", "PROGRAMFILES(X86)", "PROGRAMDATA", "COMSPEC", "PROCESSOR_ARCHITECTURE",
]);
const leases = folder => path.join(folder, "plugins");
const pluginRoot = path.join(__dirname, "..", "dist", "Spider-Companion-Plugin", "SpiderOverlayHost-win32-x64");

function hasRendererClients(folder = bridge.inbox(), now = Date.now()) {
  const directory = leases(folder);
  try {
    let active = false;
    for (const name of readdirSync(directory)) {
      if (!leaseName.test(name)) continue;
      const lease = path.join(directory, name);
      try {
        if (now - statSync(lease).mtimeMs <= bridge.connectionTimeout) active = true;
        else unlinkSync(lease);
      } catch {}
    }
    return active;
  } catch {
    return false;
  }
}

function useRenderer() {
  if (process.platform !== "win32") return () => {};
  const executable = [
    path.resolve(__dirname, "../../../SpiderOverlayHost.exe"),
    path.join(pluginRoot, "SpiderOverlayHost.exe"),
  ].find(candidate => existsSync(candidate));
  if (!executable) return () => {};
  const folder = bridge.inbox();
  const directory = leases(folder);
  const lease = path.join(directory, randomUUID() + ".lease");
  function pulse() {
    try { writeFileSync(lease, "", { mode: 0o600 }); } catch {}
  }
  try { mkdirSync(directory, { recursive: true, mode: 0o700 }); } catch { return () => {}; }
  pulse();
  const heartbeat = setInterval(pulse, bridge.connectionInterval);
  heartbeat.unref();
  const env = Object.fromEntries(Object.entries(process.env).filter(([key]) => windowsEnvironment.has(key.toUpperCase())));
  const renderer = spawn(executable, ["--user-data-dir=" + path.join(path.dirname(folder), "overlay-profile")], {
    env: { ...env, SPIDER_COMPANION_INBOX: folder, SPIDER_COMPANION_MANAGED: "1" },
    windowsHide: true, detached: true, stdio: "ignore",
  });
  renderer.on("error", () => {});
  renderer.unref();
  function release() {
    clearInterval(heartbeat);
    try { unlinkSync(lease); } catch {}
    process.off("exit", release);
  }
  process.once("exit", release);
  return release;
}

module.exports = { hasRendererClients, useRenderer };
