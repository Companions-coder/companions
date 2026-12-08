let api;

function windowsApi() {
  if (process.platform !== "win32") return null;
  if (api !== undefined) return api;
  try {
    const koffi = require("koffi");
    const kernel = koffi.load("kernel32.dll");
    const fileTime = koffi.struct({ low: "uint32", high: "uint32" });
    const processEntry = koffi.struct({
      size: "uint32", usage: "uint32", pid: "uint32", heap: "uintptr_t", module: "uint32",
      threads: "uint32", parent: "uint32", priority: "int32", flags: "uint32",
      executable: koffi.array("char", 260, "String"),
    });
    const timeOut = koffi.out(koffi.pointer(fileTime));
    const entryInOut = koffi.inout(koffi.pointer(processEntry));
    api = {
      open: kernel.func("__stdcall", "OpenProcess", "void *", ["uint32", "int32", "uint32"]),
      close: kernel.func("__stdcall", "CloseHandle", "int32", ["void *"]),
      times: kernel.func("__stdcall", "GetProcessTimes", "int32", ["void *", timeOut, timeOut, timeOut, timeOut]),
      error: kernel.func("__stdcall", "GetLastError", "uint32", []),
      snapshot: kernel.func("__stdcall", "CreateToolhelp32Snapshot", "void *", ["uint32", "uint32"]),
      first: kernel.func("__stdcall", "Process32First", "int32", ["void *", entryInOut]),
      next: kernel.func("__stdcall", "Process32Next", "int32", ["void *", entryInOut]),
      entrySize: koffi.sizeof(processEntry),
      invalidHandle: (1n << BigInt(koffi.sizeof("void *") * 8)) - 1n,
      address: koffi.address,
    };
  } catch {
    api = null;
  }
  return api;
}

function stamp(time) {
  return time.high.toString(16).padStart(8, "0") + time.low.toString(16).padStart(8, "0");
}

function processTimes(win, pid) {
  const handle = win.open(0x1000, 0, pid); // PROCESS_QUERY_LIMITED_INFORMATION
  if (!handle) return win.error() === 87 ? false : null; // ERROR_INVALID_PARAMETER
  try {
    const created = {};
    const exited = {};
    if (!win.times(handle, created, exited, {}, {})) return null;
    return { started: stamp(created), exited: Boolean(exited.low || exited.high) };
  } finally {
    win.close(handle);
  }
}

function findHost(executable) {
  const win = windowsApi();
  if (!win) return undefined;
  const snapshot = win.snapshot(2, 0); // TH32CS_SNAPPROCESS
  if (!snapshot || win.address(snapshot) === win.invalidHandle) return undefined;
  const processes = new Map();
  try {
    const entry = { size: win.entrySize };
    for (let ok = win.first(snapshot, entry); ok; ok = win.next(snapshot, entry)) {
      processes.set(entry.pid, { parent: entry.parent, executable: entry.executable.toLowerCase() });
    }
  } finally {
    win.close(snapshot);
  }
  let pid = process.ppid;
  // Follow the shell that the hook was launched through to its owning harness.
  for (let depth = 0; pid && depth < 12; depth++) {
    const entry = processes.get(pid);
    if (entry?.executable === executable) {
      const times = processTimes(win, pid);
      if (times && !times.exited) return { pid, started: times.started };
      return undefined;
    }
    pid = entry?.parent;
  }
  return undefined;
}

function isRunning({ pid, started }) {
  const win = windowsApi();
  if (!win) return null;
  const times = processTimes(win, pid);
  if (!times) return times;
  // A reused process ID belongs to a different run.
  return !times.exited && times.started === started;
}

module.exports = { findHost, isRunning };
