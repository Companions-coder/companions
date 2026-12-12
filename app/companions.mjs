import { app, BrowserWindow, globalShortcut, ipcMain, Menu, nativeImage, net, protocol, screen, Tray } from "electron";
import { existsSync, mkdirSync, readFileSync, renameSync, writeFileSync } from "node:fs";
import path from "node:path";
import { fileURLToPath, pathToFileURL } from "node:url";
import { approach, desktopLimits, dragTarget, followTarget, movementPhase, overlaySize, patrolTarget, resizePosition,
  postureClip, selectionFrom, sizeOptions, steer, taskbarArea } from "./companion-motion.mjs";
import { foregroundDisplay, observeForeground, observeTaskbars } from "./desktop.mjs";
import { sampleFlight, seatOnBar, seatOnWindow, webCorner, webFlight } from "./spider-desktop.mjs";
import { characters } from "./characters.mjs";

const root = fileURLToPath(new URL("../", import.meta.url));
const modelRoot = path.join(root, "models", "spider-man");
const manifest = JSON.parse(readFileSync(path.join(modelRoot, "manifest.json"), "utf8"));
const origin = "spider://companion";
const files = new Map([
  ["/overlay.html", path.join(root, "app", "renderer", "overlay.html")],
  ["/build/overlay.js", path.join(root, "build", "overlay.js")],
  ["/manifest.json", path.join(modelRoot, "manifest.json")],
  ...manifest.models.map(model => [`/models/${model.file}`, path.join(modelRoot, model.file)]),
]);

const availableCharacters = new Set();
for (const [id, character] of characters) {
  const file = path.join(root, "models", id, character.file);
  if (!existsSync(file)) continue;
  availableCharacters.add(id);
  files.set(`/${id}/${character.file}`, file);
}
const shortcut = "Alt+Shift+Space";
let size;
let preferences;
let settingsPath;
let win;
let tray;
let ready = false;
let timer;
let locked = false;
let menuOpen = false;
let drag = null;
let actorReady = false;
let hitSample = 0;
let hoverSample = 0;
let pointerSent = false;
let action = null;
let actionId = 0;
let currentDisplay;
let position;
let leftOrRight = 1;
let turnUntil = 0;
let followSide = 1;
let direction = "right";
let lastTick = 0;
let lastState;
let lastPhase;
let lastBounds;
let lastPointer;
let pointerMovedAt = 0;
let taskbars = [];
let readTaskbars;
let taskbarSample = -Infinity;
let foreground;
let flight = null;
let returnSpot = null;
let nextSwing = 0;
let windowSeat = null;
let seatSample = -Infinity;

function cancelWeb() {
  flight = returnSpot = windowSeat = null;
  nextSwing = 0;
}

function activeSeat(display, limits, pointer, read = foreground) {
  const front = foregroundDisplay(screen, read(), pointer);
  return front.display.id === display.id ? seatOnWindow(limits, front.foreground, size) : null;
}

app.setName("Companions");
protocol.registerSchemesAsPrivileged([
  { scheme: "spider", privileges: { standard: true, secure: true, supportFetchAPI: true } },
]);

function loadPreferences() {
  let saved;
  settingsPath = path.join(app.getPath("userData"), "desktop-preferences.json");
  try { saved = JSON.parse(readFileSync(settingsPath, "utf8")); } catch {}
  preferences = selectionFrom(saved, manifest.models, availableCharacters);
  preferences.size = sizeOptions.includes(saved?.size) ? saved.size : 100;
  if ((saved?.category !== preferences.category && availableCharacters.has(preferences.category)) ||
      (saved?.model && saved.model !== preferences.model)) {
    savePreferences({});
  }
  size = overlaySize(preferences.size);
  if (preferences.spot) {
    position = preferences.spot;
    currentDisplay = screen.getDisplayNearestPoint(position).id;
  }
}

function savePreferences(change) {
  preferences = { ...preferences, ...change };
  try {
    mkdirSync(path.dirname(settingsPath), { recursive: true });
    writeFileSync(settingsPath + ".tmp", JSON.stringify(preferences));
    renameSync(settingsPath + ".tmp", settingsPath);
  } catch (error) {
    console.warn("Could not save companion preferences:", error.message);
  }
}

function setHit(enabled) {
  if (locked === enabled) return;
  locked = enabled;
  win.setIgnoreMouseEvents(!enabled);
}

function publish(phase, grounded, speed, extra = {}) {
  if (!ready) return;
  const { category, model } = preferences;
  const character = characters.get(category);
  const label = character?.name ?? manifest.models.find(entry => entry.id === model).name;
  const state = {
    desktop: true,
    category,
    model: character ? category : model,
    phase,
    label,
    direction,
    speed: !character || character.walkSpeed ? Math.round(speed * 10) / 10 : Math.round(speed / 8) * 8,
    scale: preferences.size / 100,
    actionId: action?.id ?? null,
    edge: grounded ? size.height - 2 : null,
    ...extra,
  };
  const key = JSON.stringify(state);
  if (lastState !== key) {
    lastPhase = phase;
    lastState = key;
    win.webContents.send("actor:state", state);
  }
}

function setBounds(rect) {
  const { x, y, width, height } = rect;
  if (lastBounds?.x === x && lastBounds.y === y && lastBounds.width === width && lastBounds.height === height) return;
  lastBounds = rect;
  win.setBounds(rect);
}

function swingTo(destination, limits, now) {
  if (Math.hypot(position.x-destination.x, position.y-destination.y) < 3) return;
  flight = webFlight(position, destination, limits, size, now);
  setHit(false);
  hoverSample = hitSample;
  pointerSent = false;
  win.webContents.send("actor:pointer", null);
}

function advanceFlight(now) {
  const step = sampleFlight(flight, now);
  position = { x: step.x, y: step.y };
  if (!step.done) {
    setBounds(flight.bounds);
    publish("swinging", false, 0, { flight: step.view, actionId: null });
    return true;
  }
  flight = null;
  nextSwing = now + 450;
  if (action?.phase === "travel") {
    if (preferences.mode === "stay") savePreferences({ spot: position });
    action = null;
  } else if (action?.phase === "return") {
    action = returnSpot = null;
  }
  if (!action && preferences.mode !== "sit") {
    action = { phase: "land", id: ++actionId };
  }
  return false;
}

function webDestination(phase, limits) {
  if (phase === "sleep_enter" || phase === "sleep" || phase === "wake") {
    return webCorner(limits, returnSpot.x);
  }
  if (["hang_enter", "hanging", "hang_exit"].includes(phase)) return { x: position.x, y: limits.minY };
  if (phase === "return") return returnSpot;
  if (phase === "travel") {
    const fraction = position.x > (limits.minX + limits.maxX)/2 ? .22 : .78;
    return { x: limits.minX + fraction*(limits.maxX-limits.minX), y: position.y };
  }
  return null;
}

function tick() {
  if (!ready || !preferences.visible) return;
  const now = performance.now();
  const delta = (now - lastTick) / 1000;
  lastTick = now;
  if (now - taskbarSample >= 650) {
    taskbarSample = now;
    taskbars = readTaskbars();
  }
  const pointer = screen.getCursorScreenPoint();
  if (!lastPointer || Math.hypot(pointer.x - lastPointer.x, pointer.y - lastPointer.y) > 7) {
    lastPointer = pointer;
    pointerMovedAt = now;
  }
  const nearest = screen.getDisplayNearestPoint(pointer);
  const displays = screen.getAllDisplays();
  const display = displays.find(item => item.id === currentDisplay);
  const paused = menuOpen || !!drag || (actorReady && position && approach({ ...position, ...size }, pointer));
  const draggedTo = drag && dragTarget(drag, pointer);
  const activeDisplay = !display || draggedTo || (preferences.mode === "follow" && !paused && !action)
    ? nearest : display;
  const ground = taskbarArea(activeDisplay, taskbars);
  const limits = desktopLimits(ground, size);
  const spider = preferences.category === "spider-man";
  if (draggedTo) {
    if (spider) {
      cancelWeb();
      action = null;
    }
    drag.moved = true;
    currentDisplay = activeDisplay.id;
    position = draggedTo;
  } else if (!position || currentDisplay !== activeDisplay.id) {
    if (flight || returnSpot) {
      cancelWeb();
      action = null;
    }
    currentDisplay = activeDisplay.id;
    const originX = position ? pointer.x - size.width / 2 : limits.maxX - 24;
    position = { x: Math.max(limits.minX, Math.min(limits.maxX, originX)), y: limits.maxY };
    followSide = originX > (limits.minX + limits.maxX) / 2 ? -1 : 1;
  }
  if (flight && advanceFlight(now)) return;
  // Display and work-area changes can invalidate a previously valid position.
  position = {
    x: Math.max(limits.minX, Math.min(limits.maxX, position.x)),
    y: Math.max(limits.minY, Math.min(limits.maxY, position.y)),
  };
  const pace = characters.get(preferences.category)?.walkSpeed;
  const baseSpeed = pace ? pace * preferences.size / 100 : spider ? 74 * preferences.size / 100 : 86;
  const rest = preferences.mode === "sit" || (preferences.mode === "follow" && now - pointerMovedAt >= 5000);
  let target = position;
  if (preferences.mode === "guard" && !drag) {
    target = Math.abs(position.y - limits.maxY) > 2 ? { x: position.x, y: limits.maxY }
      : patrolTarget(position, limits, leftOrRight);
    if (target.facing && target.facing !== leftOrRight) {
      leftOrRight = target.facing;
      if (pace) turnUntil = now + 820;
    }
    if (pace && now < turnUntil) target = position;
  } else if (rest) {
    target = { x: position.x, y: limits.maxY };
  } else if (preferences.mode === "follow") {
    target = followTarget(pointer, limits, size, followSide);
    followSide = target.side;
  }
  let seat, corner;
  if (spider && !drag?.moved && actorReady) {
    const onWindow = action?.phase === "sitting";
    const autoSeat = !action && rest && preferences.mode === "follow";
    if (onWindow || autoSeat) {
      if (now - seatSample >= 140) {
        seatSample = now;
        windowSeat = activeSeat(activeDisplay, limits, pointer, action?.readWindow);
      }
      if (onWindow && !windowSeat) action = { phase: "return", id: ++actionId };
    }
    const destination = webDestination(action?.phase, limits);
    if (destination) {
      corner = destination.side;
      const to = { x: Math.max(limits.minX, Math.min(limits.maxX, destination.x)),
        y: Math.max(limits.minY, Math.min(limits.maxY, destination.y)) };
      if (!action.arrived) {
        action.arrived = true;
        swingTo(to, limits, now);
        if (flight && advanceFlight(now)) return;
        if (action?.phase === "return") action = returnSpot = null;
      }
      position = target = to;
    } else if (!action || onWindow) {
      const perch = (onWindow || autoSeat) && windowSeat;
      if (perch) target = { x: perch.x, y: perch.y };
      const distance = Math.hypot(position.x-target.x, position.y-target.y);
      const relocate = rest || onWindow;
      const jump = distance > size.width*1.35 || Math.abs(position.y-target.y) > size.height*.38;
      const move = (!menuOpen || onWindow) && !drag && (!paused || relocate);
      const useWeb = relocate || (preferences.mode === "guard" ? Math.abs(position.y-target.y) > 2 : jump);
      if (move && relocate && (lastPhase === "sitting" || distance < 3)) {
        position = target = { x: target.x, y: target.y };
      } else if (move && useWeb && distance >= 3 && (relocate || now >= nextSwing)) {
        swingTo(target, limits, now);
        if (flight && advanceFlight(now)) return;
      }
      if (relocate && position.x === target.x && position.y === target.y) {
        seat = perch || seatOnBar(limits, activeDisplay.bounds, size, position.x);
      }
    }
  }
  const motion = spider ? manifest.animations : characters.get(preferences.category)?.animations;
  // The menu and pointer pause travel, but standing must still finish before
  // either can release the character into a walk.
  const remainSeated = !!seat || (rest && Math.abs(position.y - limits.maxY) <= 1 && !drag?.moved);
  if (!action && actorReady && !(spider && drag?.moved) && !remainSeated && postureClip(motion, lastPhase, "idle") === "stand_up") {
    action = { phase: "stand_up", id: ++actionId };
  }
  if (spider && action?.phase === "stand_up" && Math.abs(position.y - limits.maxY) <= 1) {
    seat = seatOnBar(limits, activeDisplay.bounds, size, position.x);
  }
  const step = steer(position, target, baseSpeed, delta, paused || Boolean(action) || !actorReady);
  position = { x: step.x, y: step.y };
  if (step.direction) direction = step.direction;
  setBounds({ x: Math.round(position.x), y: Math.round(seat?.y ?? position.y), ...size });
  const inside = approach(lastBounds, pointer, 0);
  if (drag) {
    setHit(true);
  } else if (inside && actorReady) {
    pointerSent = true;
    win.webContents.send("actor:pointer", { x: pointer.x - lastBounds.x, y: pointer.y - lastBounds.y, sample: ++hitSample });
  } else if (pointerSent) {
    pointerSent = false;
    setHit(false);
    win.webContents.send("actor:pointer", null);
    hoverSample = ++hitSample;
  }
  const grounded = Math.abs(position.y - limits.maxY) <= 1;
  const phase = movementPhase(preferences.category, step.speed, rest && grounded && !drag?.moved);
  const active = action?.phase ?? (seat ? "sitting" : drag?.moved && motion?.picked_up ? "picked_up" : phase);
  publish(active, grounded, step.speed, seat ? { edge: seat.edge }
    : corner ? { corner, edge: null } : {});
}

function changeSize(percent) {
  if (percent === preferences.size) return;
  const next = overlaySize(percent);
  flight = null;
  seatSample = -Infinity;
  if (action) action.arrived = false;
  if (position) position = resizePosition(position, size, next);
  if (returnSpot) returnSpot = resizePosition(returnSpot, size, next);
  size = next;
  savePreferences({ size: percent, spot: preferences.mode === "stay" ? returnSpot ?? position : undefined });
  hoverSample = hitSample;
  setHit(false);
  tick();
}

function select(change) {
  if (returnSpot && !change.mode) position = returnSpot;
  cancelWeb();
  if (!change.mode || change.mode === "sit" || action?.phase !== "stand_up") action = null;
  turnUntil = 0;
  if (change.mode) change.spot = change.mode === "stay" ? position : undefined;
  if ((change.model && change.model !== preferences.model) ||
      (change.category && change.category !== preferences.category)) {
    actorReady = false;
    lastPhase = null;
    setHit(false);
  }
  savePreferences({ ...change, visible: true });
  pointerMovedAt = performance.now();
  win.showInactive();
  tick();
}

function playAction(phase, readWindow) {
  if (preferences.category === "spider-man") {
    flight = null;
    if (["sleep_enter", "hang_enter", "hanging", "sitting"].includes(phase)) {
      returnSpot ??= position;
      seatSample = -Infinity;
    } else if (returnSpot && !["wake", "sleep", "hang_exit", "return"].includes(phase)) {
      position = returnSpot;
      cancelWeb();
    }
  }
  action = { phase, id: ++actionId, readWindow };
  if (!preferences.visible) {
    savePreferences({ visible: true });
    win.showInactive();
  }
  tick();
}

function toggle() {
  drag = null;
  savePreferences({ visible: !preferences.visible });
  if (preferences.visible) {
    win.showInactive();
    tick();
  } else {
    setHit(false);
    win.webContents.send("actor:pointer", null);
    win.hide();
  }
}

function showMenu() {
  if (menuOpen) return;
  const character = characters.get(preferences.category);
  const choice = (label, mode) => ({
    label, type: "radio", checked: preferences.mode === mode, click: () => select({ mode }),
  });
  const template = [
    choice("Follow", "follow"),
    choice("Sit", "sit"),
    choice("On Guard", "guard"),
    choice("Stay here", "stay"),
    { label: "Dance", click: () => playAction("dance") },
  ];
  const catalog = character ?? manifest;
  if (catalog.animations.sleep_enter) {
    const selected = character ?? manifest.models.find(entry => entry.id === preferences.model);
    const sleeping = action?.phase === "sleep" || action?.phase === "sleep_enter";
    const webActions = [];
    if (!character) {
      const display = screen.getAllDisplays().find(item => item.id === currentDisplay);
      const readWindow = foreground.capture?.();
      const seat = display && activeSeat(display, desktopLimits(taskbarArea(display, taskbars), size),
        screen.getCursorScreenPoint(), readWindow);
      const hanging = action?.phase === "hanging" || action?.phase === "hang_enter";
      const sitting = action?.phase === "sitting";
      webActions.push(
        { label: "Web swing", click: () => playAction("travel") },
        { label: hanging ? "Drop down" : "Hang upside down", click: () => playAction(hanging ? "hang_exit" : "hang_enter") },
        { label: sitting ? "Leave window" : "Sit on window", enabled: sitting || Boolean(seat),
          click: () => playAction(sitting ? "return" : "sitting", readWindow) },
      );
    }
    template.push({ label: selected.name + "’s actions", submenu: [
      ...Object.entries(catalog.animations).filter(([, clip]) => clip.label)
        .map(([id, clip]) => ({ label: !character && selected[id] ? selected[id] : clip.label, click: () => playAction(id) })),
      ...webActions,
      { label: sleeping ? "Wake up" : "Sleep", click: () => playAction(sleeping ? "wake" : "sleep_enter") },
    ] });
  }
  template.push(
    { type: "separator" },
    { label: "Size", submenu: sizeOptions.map(percent => ({
      label: percent === 100 ? "100% (default)" : percent + "%",
      type: "radio", checked: percent === preferences.size, click: () => changeSize(percent),
    })) },
    { label: "Choose companion", submenu: [
      ...Array.from(characters, ([category, entry]) => ({
        label: entry.name, enabled: availableCharacters.has(category), type: "checkbox",
        checked: preferences.category === category,
        click: () => { if (preferences.category !== category) select({ category }); },
      })),
      { label: "Spider-Man", submenu: manifest.models.map(model => ({
        label: model.name, type: "radio",
        checked: preferences.category === "spider-man" && preferences.model === model.id,
        click: () => {
          if (preferences.category !== "spider-man" || preferences.model !== model.id) {
            select({ category: "spider-man", model: model.id });
          }
        },
      })) },
    ] },
    { label: preferences.visible ? "Hide companion" : "Show companion", click: toggle,
      accelerator: globalShortcut.isRegistered(shortcut) ? shortcut : undefined },
    { label: "Quit Companions", click: () => app.quit() },
  );
  const menu = Menu.buildFromTemplate(template);
  menuOpen = true;
  menu.popup({ window: win, ...screen.getCursorScreenPoint(), callback: () => { menuOpen = false; } });
}

async function start() {
  loadPreferences();
  protocol.handle("spider", request => {
    const url = new URL(request.url);
    const file = url.hostname === "companion" && files.get(url.pathname);
    return request.method === "GET" && file ? net.fetch(pathToFileURL(file).href)
      : new Response("Unavailable", { status: 404 });
  });
  readTaskbars = observeTaskbars(screen);
  foreground = observeForeground();
  win = new BrowserWindow({
    ...size, show: false, frame: false, transparent: true, skipTaskbar: true,
    alwaysOnTop: true, focusable: false, resizable: false, movable: false, hasShadow: false,
    backgroundColor: "#00000000", title: "Companions",
    webPreferences: {
      preload: path.join(root, "app", "preload.cjs"), sandbox: true, contextIsolation: true, nodeIntegration: false,
    },
  });
  win.setAlwaysOnTop(true, "screen-saver");
  win.setIgnoreMouseEvents(true);
  win.webContents.setWindowOpenHandler(() => ({ action: "deny" }));
  win.webContents.on("will-navigate", event => event.preventDefault());
  win.webContents.on("render-process-gone", () => {
    ready = false;
    actorReady = false;
    setHit(false);
    win.hide();
  });
  const fromOverlay = event => event.sender === win.webContents;
  ipcMain.on("actor:press", (event, x, y) => {
    if (!fromOverlay(event) || !locked || !actorReady || !preferences.visible || drag || menuOpen) return;
    if (!Number.isFinite(x) || !Number.isFinite(y)) return;
    drag = { pointer: { x: lastBounds.x + x, y: lastBounds.y + y },
      position: { x: lastBounds.x, y: lastBounds.y }, moved: false };
    hoverSample = hitSample;
  });
  ipcMain.on("actor:release", (event, cancelled) => {
    if (!fromOverlay(event) || !drag) return;
    if (!cancelled) tick();
    const { moved, position: origin } = drag;
    drag = null;
    if (cancelled) {
      position = origin;
      currentDisplay = screen.getDisplayNearestPoint(origin).id;
    } else if (moved) {
      savePreferences({ mode: "stay", spot: position });
      if (!action && characters.get(preferences.category)?.animations.land) {
        action = { phase: "land", id: ++actionId };
      }
    } else {
      showMenu();
    }
    tick();
  });
  ipcMain.on("actor:hover", (event, hovered, sample) => {
    if (!fromOverlay(event) || drag || !actorReady || !preferences.visible || typeof hovered !== "boolean") return;
    if (sample === undefined && !hovered) { setHit(false); return; }
    if (!Number.isInteger(sample) || sample <= hoverSample || sample > hitSample) return;
    hoverSample = sample;
    const pointer = screen.getCursorScreenPoint();
    setHit(hovered && approach(lastBounds, pointer, 0));
  });
  ipcMain.on("actor:menu", event => {
    if (fromOverlay(event) && locked && preferences.visible) showMenu();
  });
  ipcMain.on("actor:ready", (event, category, model) => {
    if (fromOverlay(event) && preferences.category === category &&
        (characters.has(category) ? category : preferences.model) === model) actorReady = true;
  });
  ipcMain.on("actor:action-done", (event, id) => {
    if (fromOverlay(event) && action?.id === id) {
      const next = (characters.get(preferences.category) ?? manifest).animations[action.phase]?.next;
      if (next) {
        playAction(next);
        return;
      }
      if (["wake", "hang_exit"].includes(action.phase) && returnSpot) {
        playAction("return");
        return;
      }
      action = null;
      tick();
    }
  });
  tray = new Tray(nativeImage.createFromPath(path.join(modelRoot, "tray.png"))
      .resize({ width: 24, height: 24 }));
  tray.setToolTip("Companions");
  tray.on("click", showMenu);
  tray.on("right-click", showMenu);
  if (!globalShortcut.register(shortcut, toggle)) {
    console.warn("Visibility shortcut unavailable. Use the Companions tray menu.");
  }
  for (const event of ["display-added", "display-removed", "display-metrics-changed"]) {
    screen.on(event, () => { taskbarSample = -Infinity; tick(); });
  }
  await win.loadURL(`${origin}/overlay.html`);
  ready = true;
  lastTick = performance.now();
  timer = setInterval(tick, 24);
  tick();
  if (preferences.visible) win.showInactive();
}

if (!app.requestSingleInstanceLock()) app.quit();
else {
  app.on("second-instance", () => { if (ready && !preferences.visible) toggle(); });
  app.on("window-all-closed", () => {});
  app.on("before-quit", () => { clearInterval(timer); globalShortcut.unregisterAll(); });
  void app.whenReady().then(start).catch(error => { console.error(error); app.quit(); });
}
