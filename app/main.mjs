import { app, BrowserWindow, globalShortcut, ipcMain, Menu, nativeImage, net, protocol, screen, Tray } from "electron";
import { mkdirSync, readFileSync, renameSync, writeFileSync } from "node:fs";
import path from "node:path";
import { fileURLToPath, pathToFileURL } from "node:url";
import bridge from "../hooks/bridge.cjs";
import renderer from "../hooks/renderer.cjs";
import { ActivityObserver } from "./activity.mjs";
import { Cast } from "./cast.mjs";
import { foregroundDisplay, observeForeground, perch, stepFollower } from "./desktop.mjs";

const root = fileURLToPath(new URL("../", import.meta.url));
const origin = "spider://companion";
const modelDir = path.join(root, "models", "spider-man");
const manifest = JSON.parse(readFileSync(path.join(modelDir, "manifest.json"), "utf8"));
const catalog = manifest.models;
const modelIds = new Set(catalog.map(model => model.id));
const files = new Map([
  ["/overlay.html", "app/renderer/overlay.html"], ["/build/overlay.js", "build/overlay.js"],
  ["/manifest.json", "models/spider-man/manifest.json"],
  ...catalog.map(model => [`/models/${model.file}`, `models/spider-man/${model.file}`]),
]);
const names = { codex: "Codex", claude: "Claude Code", opencode: "OpenCode", omp: "OMP" };
const runStates = {
  working: "Working", typing: "Editing", checking: "Checking", browsing: "Browsing",
  researching: "Researching", needs_input: "Waiting for input", redirected: "Redirected",
};
const inbox = bridge.inbox();
const activity = new ActivityObserver(inbox);
const actors = new Map();
const cast = new Cast();
const shortcut = "Ctrl+Alt+Shift+Space";
const restDelay = 6500;

let standalone = process.env.SPIDER_COMPANION_MANAGED !== "1";
let preferences = { model: manifest.defaultModel, workerModels: [...modelIds], limit: 3, placement: "follow", visible: true };
let settingsFile;
let tray;
let foreground = () => null;
let timer;
let hitTestTimer;
let currentWork = [];
let currentPerch;
let layoutKey;
let pendingPerch;
let newPerchAt = 0;
let trayLabel;
let forcePosition = false;
let quitting = false;
let clientsLeftAt;
let greetUntil = 0;
let menuOpenedAt = -Infinity;

protocol.registerSchemesAsPrivileged([
  { scheme: "spider", privileges: { standard: true, secure: true, supportFetchAPI: true, corsEnabled: true } },
]);

function loadPreferences() {
  settingsFile = path.join(app.getPath("userData"), "overlay-preferences.json");
  try {
    const saved = JSON.parse(readFileSync(settingsFile, "utf8"));
    if (modelIds.has(saved.model)) preferences.model = saved.model;
    if (Array.isArray(saved.workerModels)) {
      preferences.workerModels = [...new Set(saved.workerModels.filter(id => modelIds.has(id)))];
    }
    if ([1, 2, 3, 4, 5].includes(saved.limit)) preferences.limit = saved.limit;
    if (["auto", "top", "bottom", "follow"].includes(saved.placement)) preferences.placement = saved.placement;
    if (typeof saved.visible === "boolean") preferences.visible = saved.visible;
  } catch {}
}

function updatePreferences(change) {
  const next = { ...preferences, ...change };
  const temporary = settingsFile + ".tmp";
  try {
    writeFileSync(temporary, JSON.stringify(next), "utf8");
    renameSync(temporary, settingsFile);
  } catch (error) {
    console.warn("Could not save companion preferences:", error.message);
  }
  preferences = next;
  layoutKey = null;
  synchronize();
}

function setActorHover(actor, hovered) {
  if (actor.hovered === hovered) return;
  actor.hovered = hovered;
  actor.win.setIgnoreMouseEvents(!hovered);
}

function updateHitTest(pointer) {
  const actor = actors.get("lead");
  if (!actor?.ready || !preferences.visible) return;
  const bounds = actor.win.getContentBounds();
  const x = pointer.x - bounds.x;
  const y = pointer.y - bounds.y;
  const inside = x >= 0 && x < bounds.width && y >= 0 && y < bounds.height;
  if (inside) {
    actor.pointerInside = true;
    actor.win.webContents.send("actor:pointer", { x, y });
  } else if (actor.pointerInside) {
    actor.pointerInside = false;
    setActorHover(actor, false);
    actor.win.webContents.send("actor:pointer", null);
  }
}

function createActor(slot, position, size) {
  const win = new BrowserWindow({
    ...position, ...size, show: false, frame: false, transparent: true, skipTaskbar: true,
    alwaysOnTop: true, focusable: false, resizable: false, movable: false, hasShadow: false,
    backgroundColor: "#00000000", title: "Spider Companion",
    webPreferences: {
      preload: path.join(root, "app", "preload.cjs"), sandbox: true, contextIsolation: true, nodeIntegration: false,
    },
  });
  const actor = { win, ready: false, data: null, travel: null, target: position };
  actors.set(slot, actor);
  if (slot === "lead") setActorHover(actor, false);
  else win.setIgnoreMouseEvents(true);
  win.webContents.setWindowOpenHandler(() => ({ action: "deny" }));
  win.webContents.on("will-navigate", event => event.preventDefault());
  win.webContents.once("did-finish-load", () => {
    actor.ready = true;
    if (actor.data) win.webContents.send("actor:state", actor.data);
    if (preferences.visible) win.showInactive();
  });
  win.webContents.on("render-process-gone", () => {
    actor.ready = false;
    if (slot === "lead") setActorHover(actor, false);
  });
  void win.loadURL(`${origin}/overlay.html`).catch(error => {
    if (!win.isDestroyed()) console.error(error.message);
  });
  return actor;
}

function choosePerch(count, following) {
  const pointer = screen.getCursorScreenPoint();
  if (following) {
    const display = screen.getDisplayNearestPoint(pointer);
    const follow = actors.get("lead")?.follow;
    const candidate = perch({ area: display.workArea, pointer, mode: "follow", count, followSide: follow?.side });
    return { ...candidate, display: display.id, anchor: follow?.resting ? "desktop" : "roaming" };
  }
  const { display, foreground: front } = foregroundDisplay(screen, foreground(), pointer);
  const mode = preferences.placement === "follow" ? "auto" : preferences.placement;
  const candidate = perch({ area: display.workArea, foreground: front, pointer, mode, count });
  const key = JSON.stringify(candidate);
  if (!currentPerch || currentPerch.display !== display.id || !layoutKey || forcePosition || currentPerch.positions.length !== count) {
    currentPerch = { ...candidate, display: display.id };
    layoutKey = key;
    forcePosition = false;
    pendingPerch = null;
  } else if (key === layoutKey) {
    pendingPerch = null;
  } else if (key !== pendingPerch) {
    pendingPerch = key;
    newPerchAt = Date.now();
  } else if (Date.now() - newPerchAt > 800) {
    currentPerch = { ...candidate, display: display.id };
    layoutKey = key;
    pendingPerch = null;
  }
  return currentPerch;
}

function followCursor(pointer, now) {
  const actor = actors.get("lead");
  const follow = actor?.follow;
  if (!follow || !actor.ready || !preferences.visible) return;
  const display = screen.getDisplayNearestPoint(pointer);
  const place = perch({ area: display.workArea, pointer, mode: "follow", count: 1, followSide: follow.side });
  follow.side = place.side;
  if (Math.hypot(pointer.x - follow.lastPointer.x, pointer.y - follow.lastPointer.y) >= 9) {
    follow.lastPointer = pointer;
    follow.movedAt = now;
  }

  const [nearPointer] = place.positions;
  const parking = now - follow.movedAt >= restDelay;
  const area = display.workArea;
  const parkingX = Math.max(area.x, Math.min(follow.position.x, area.x + area.width - place.size.width));
  const target = parking ? { x: parkingX, y: area.y + area.height - place.size.height }
    : nearPointer;
  const elapsed = (now - follow.steppedAt) / 1000;
  follow.steppedAt = now;
  const nearBody = actor.hovered || (actor.pointerInside && !follow.motion?.pace) || now - menuOpenedAt < 1500;
  const changedDisplay = actor.display !== display.id;
  const next = changedDisplay ? { ...nearPointer, pace: 0 }
    : nearBody || Date.now() < greetUntil ? { ...follow.position, pace: 0 }
    : stepFollower(follow.position, target, elapsed, follow.motion?.pace > 0);
  const facing = Math.sign(next.x - follow.position.x) || Math.sign(pointer.x - next.x - place.size.width / 2);
  follow.resting = parking && !changedDisplay && Math.abs(target.y - next.y) <= 10;
  follow.position = next;
  const bounds = { x: Math.round(next.x), y: Math.round(next.y), ...place.size };
  if (Object.keys(bounds).some(key => actor.target[key] !== bounds[key])) {
    actor.win.setBounds(bounds);
    actor.target = bounds;
  }
  actor.display = display.id;
  const motion = { pace: next.pace, facing: facing || 1 };
  if (motion.pace !== follow.motion?.pace || motion.facing !== follow.motion?.facing) {
    follow.motion = motion;
    actor.win.webContents.send("actor:follow", motion);
  }
}

function moveActor(actor, next, size, display) {
  const old = actor.target;
  if (old.x === next.x && old.y === next.y && old.width === size.width &&
      old.height === size.height && actor.display === display) return;
  const win = actor.win;
  const start = win.getBounds();
  const crossedDisplay = actor.display !== display;
  actor.target = { ...next, ...size };
  actor.display = display;
  clearInterval(actor.travel);
  const distance = Math.hypot(start.x - next.x, start.y - next.y);
  if (!actor.ready || crossedDisplay || !preferences.visible || distance < 16) {
    win.setBounds({ ...next, ...size });
    return;
  }
  const duration = Math.min(940, 420 + distance * .28);
  const started = performance.now();
  const direction = Math.sign(next.x - start.x) || 1;
  const swing = Math.abs(start.y - next.y) > 42 || distance > 310;
  const top = screen.getDisplayNearestPoint(next).workArea.y;
  win.webContents.send("actor:travel", { duration, direction, swing });
  actor.travel = setInterval(() => {
    if (win.isDestroyed()) {
      clearInterval(actor.travel);
      return;
    }
    const t = Math.min(1, (performance.now() - started) / duration);
    const ease = t * t * (3 - 2 * t);
    const arc = swing ? -28 * Math.sin(Math.PI * t) : 0;
    win.setBounds({
      x: Math.round(start.x + (next.x - start.x) * ease),
      y: Math.round(Math.max(top, start.y + (next.y - start.y) * ease + arc)),
      ...size,
    });
    if (t === 1) clearInterval(actor.travel);
  }, 28);
}

function synchronize() {
  if (quitting) return;
  const work = activity.snapshot();
  currentWork = work;
  const lineup = cast.lineup(work, preferences);
  const following = preferences.placement === "follow" && !lineup[0].session && lineup.length === 1;
  const place = choosePerch(lineup.length, following);
  const slots = new Set(lineup.map(entry => entry.slot));
  for (const [slot, actor] of actors) {
    if (slots.has(slot)) continue;
    clearInterval(actor.travel);
    actor.win.destroy();
    actors.delete(slot);
  }
  for (const [index, entry] of lineup.entries()) {
    const { slot, session, model } = entry;
    const actor = actors.get(slot) || createActor(slot, place.positions[index], place.size);
    const label = session ? names[session.source] || session.source : "Spider Companion";
    const data = {
      model, label, key: session?.key || null, phase: session?.phase || "idle",
      waiting: Boolean(session?.waiting || (slot === "lead" && work.some(item => item.waiting && item.parent === session?.key))),
      anchor: place.anchor, edge: place.edge,
      greet: slot === "lead" && !session && Date.now() < greetUntil,
    };
    if (actor.ready && preferences.visible && !actor.win.isVisible()) actor.win.showInactive();
    if (!preferences.visible && actor.win.isVisible()) {
      if (slot === "lead") {
        actor.pointerInside = false;
        setActorHover(actor, false);
      }
      actor.win.hide();
    }
    if (JSON.stringify(data) !== JSON.stringify(actor.data)) {
      actor.data = data;
      if (actor.ready) actor.win.webContents.send("actor:state", data);
    }
    if (following && preferences.visible) {
      if (!actor.follow) {
        clearInterval(actor.travel);
        const { x, y } = actor.win.getBounds();
        const now = performance.now();
        actor.follow = { position: { x, y }, lastPointer: screen.getCursorScreenPoint(), movedAt: now, steppedAt: now };
      }
    } else {
      if (actor.follow) {
        actor.follow = null;
        if (actor.ready) actor.win.webContents.send("actor:follow", null);
      }
      if (!following) moveActor(actor, place.positions[index], place.size, place.display);
    }
  }
  const count = work.filter(item => item.busy).length;
  const tooltip = count ? `Spider Companion · ${count} active` : "Spider Companion";
  if (tooltip !== trayLabel) {
    tray.setToolTip(tooltip);
    trayLabel = tooltip;
  }
}

function showRun(key) {
  if (key && !currentWork.some(item => item.key === key && item.busy)) return;
  cast.select(key);
  if (key && !preferences.visible) updatePreferences({ visible: true });
  else synchronize();
}

function showMenu() {
  menuOpenedAt = performance.now();
  const runs = currentWork.filter(item => item.busy);
  tray.popUpContextMenu(Menu.buildFromTemplate([
    { label: "Say hello", enabled: actors.get("lead")?.data?.phase === "idle", click: () => {
      greetUntil = Date.now() + 1900;
      if (!preferences.visible) updatePreferences({ visible: true });
      else synchronize();
    } },
    { label: "Follow cursor", type: "checkbox", checked: preferences.placement === "follow", click: ({ checked }) =>
      updatePreferences({ placement: checked ? "follow" : "auto", visible: true }) },
    { label: "Rest by the taskbar", click: () => {
      greetUntil = 0;
      updatePreferences({ placement: "bottom", visible: true });
    } },
    { type: "separator" },
    { label: preferences.visible ? "Hide characters" : "Show characters", click: toggle,
      accelerator: globalShortcut.isRegistered(shortcut) ? shortcut : undefined },
    { label: "Active runs", enabled: runs.length > 0, submenu: [
      { label: "Follow automatically", type: "radio", checked: !runs.some(item => item.key === cast.selected),
        click: () => showRun() },
      ...runs.map(item => ({
        label: `${names[item.source] || item.source}${item.parent ? " worker" : ""} ${item.number} · ${runStates[item.phase] || "Working"}`,
        type: "radio", checked: cast.selected === item.key, click: () => showRun(item.key),
      })),
    ] },
    { label: "Main character", submenu: catalog.map(model => ({
      label: model.name, type: "radio", checked: preferences.model === model.id,
      click: () => updatePreferences({ model: model.id }),
    })) },
    { label: "Worker characters", submenu: catalog.filter(model => model.id !== preferences.model).map(model => ({
      label: model.name, type: "checkbox", checked: preferences.workerModels.includes(model.id),
      click: ({ checked }) => {
        const workerModels = new Set(preferences.workerModels);
        if (checked) workerModels.add(model.id);
        else workerModels.delete(model.id);
        updatePreferences({ workerModels: [...workerModels] });
      },
    })) },
    { label: "Position", submenu: [["auto", "Window edge"], ["top", "Hang from top"]].map(([placement, label]) => ({
      label, type: "radio", checked: preferences.placement === placement,
      click: () => updatePreferences({ placement }),
    })) },
    { label: "Visible characters", submenu: [1, 2, 3, 4, 5].map(limit => ({
      label: String(limit), type: "radio", checked: preferences.limit === limit,
      click: () => updatePreferences({ limit }),
    })) },
    { type: "separator" },
    { label: "Quit Spidey", click: () => app.quit() },
  ]), screen.getCursorScreenPoint());
}

function toggle() {
  updatePreferences({ visible: !preferences.visible });
}

const profile = app.commandLine.getSwitchValue("user-data-dir") || path.join(path.dirname(inbox), "overlay-profile");
mkdirSync(profile, { recursive: true });
app.setPath("userData", profile);

if ((!standalone && !renderer.hasRendererClients(inbox)) || !app.requestSingleInstanceLock({ standalone })) {
  app.quit();
} else {
  app.on("second-instance", (_event, _argv, _cwd, data) => {
    if (data?.standalone !== true) return;
    standalone = true;
    if (tray && !preferences.visible) updatePreferences({ visible: true });
  });
  ipcMain.on("actor:hover", (event, hovered) => {
    const actor = actors.get("lead");
    if (actor?.win.webContents === event.sender && typeof hovered === "boolean" && actor.pointerInside && preferences.visible) {
      setActorHover(actor, hovered);
    }
  });
  ipcMain.on("actor:menu", event => {
    const actor = actors.get("lead");
    if (actor?.win.webContents === event.sender && actor.hovered && preferences.visible) showMenu();
  });
  app.on("window-all-closed", () => {});
  app.on("before-quit", () => {
    quitting = true;
    clearInterval(timer);
    clearInterval(hitTestTimer);
    for (const actor of actors.values()) clearInterval(actor.travel);
    globalShortcut.unregisterAll();
  });
  void app.whenReady().then(() => {
    loadPreferences();
    if (standalone) preferences.visible = true;
    protocol.handle("spider", request => {
      const url = new URL(request.url);
      const file = url.hostname === "companion" && files.get(url.pathname);
      return file && request.method === "GET"
        ? net.fetch(pathToFileURL(path.join(root, file)).href)
        : new Response("Unavailable", { status: 404 });
    });
    foreground = observeForeground();
    tray = new Tray(nativeImage.createFromPath(path.join(modelDir, "tray.png"))
      .resize({ width: 24, height: 24 }));
    tray.on("double-click", toggle);
    tray.on("right-click", showMenu);
    if (!globalShortcut.register(shortcut, toggle)) {
      console.warn("Visibility shortcut unavailable. Double-click the Spider Companion tray icon.");
    }
    for (const event of ["display-added", "display-removed", "display-metrics-changed"]) {
      screen.on(event, () => { forcePosition = true; });
    }
    hitTestTimer = setInterval(() => {
      if (!preferences.visible) return;
      const pointer = screen.getCursorScreenPoint();
      updateHitTest(pointer);
      followCursor(pointer, performance.now());
    }, 32);
    timer = setInterval(() => {
      try { activity.poll(); } catch (error) { console.warn(error.message); }
      if (standalone || renderer.hasRendererClients(inbox)) clientsLeftAt = undefined;
      else {
        clientsLeftAt ??= Date.now();
        if (Date.now() - clientsLeftAt > 2500) {
          app.quit();
          return;
        }
      }
      synchronize();
    }, 170);
    synchronize();
  }).catch(error => {
    console.error(error);
    app.quit();
  });
}
