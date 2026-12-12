import koffi from "koffi";

export function observeTaskbars(screen) {
  if (process.platform !== "win32") return () => [];
  try {
    const user = koffi.load("user32.dll");
    const rectType = koffi.struct({ left: "int32", top: "int32", right: "int32", bottom: "int32" });
    const find = user.func("__stdcall", "FindWindowExW", "void *", ["void *", "void *", "str16", "str16"]);
    const visible = user.func("__stdcall", "IsWindowVisible", "int32", ["void *"]);
    const getRect = user.func("__stdcall", "GetWindowRect", "int32", ["void *", koffi.out(koffi.pointer(rectType))]);
    return () => {
      const taskbars = [];
      for (const name of ["Shell_TrayWnd", "Shell_SecondaryTrayWnd"]) {
        for (let window = find(null, null, name, null); window; window = find(null, window, name, null)) {
          const rect = {};
          if (!visible(window) || !getRect(window, rect)) continue;
          taskbars.push(screen.screenToDipRect(null, {
            x: rect.left, y: rect.top, width: rect.right - rect.left, height: rect.bottom - rect.top,
          }));
        }
      }
      return taskbars;
    };
  } catch {
    return () => [];
  }
}

export function observeForeground() {
  if (process.platform !== "win32") return () => null;
  try {
    const user = koffi.load("user32.dll");
    const rectType = koffi.struct({ left: "int32", top: "int32", right: "int32", bottom: "int32" });
    const foreground = user.func("__stdcall", "GetForegroundWindow", "void *", []);
    const windowRect = user.func("__stdcall", "GetWindowRect", "int32", ["void *", koffi.out(koffi.pointer(rectType))]);
    const visible = user.func("__stdcall", "IsWindowVisible", "int32", ["void *"]);
    const minimized = user.func("__stdcall", "IsIconic", "int32", ["void *"]);
    const rectSize = koffi.sizeof(rectType);
    let frameBounds;
    try {
      const desktop = koffi.load("dwmapi.dll");
      frameBounds = desktop.func("__stdcall", "DwmGetWindowAttribute", "int32",
        ["void *", "uint32", koffi.out(koffi.pointer(rectType)), "uint32"]);
    } catch {}
    function read(handle) {
      if (!handle || !visible(handle) || minimized(handle)) return null;
      const bounds = {};
      // DWMWA_EXTENDED_FRAME_BOUNDS uses physical pixels and excludes resize borders.
      if (frameBounds?.(handle, 9, bounds, rectSize) !== 0 && !windowRect(handle, bounds)) return null;
      return {
        x: bounds.left, y: bounds.top, width: bounds.right - bounds.left, height: bounds.bottom - bounds.top,
      };
    }
    const observe = () => read(foreground());
    // Keep a manually chosen seat attached to its original native window,
    // even if another app receives focus while the companion is in flight.
    observe.capture = () => {
      const handle = foreground();
      return () => read(handle);
    };
    return observe;
  } catch {
    return () => null;
  }
}

function overlap(a, b) {
  const x = Math.max(a.x, b.x);
  const y = Math.max(a.y, b.y);
  return {
    x, y,
    width: Math.max(0, Math.min(a.x + a.width, b.x + b.width) - x),
    height: Math.max(0, Math.min(a.y + a.height, b.y + b.height) - y),
  };
}

export function foregroundDisplay(screen, physicalWindow, pointer) {
  let best;
  let bestArea = 0;
  if (physicalWindow) {
    for (const display of screen.getAllDisplays()) {
      const physicalDisplay = screen.dipToScreenRect(null, display.bounds);
      const visible = overlap(physicalWindow, physicalDisplay);
      const area = visible.width * visible.height;
      if (area <= bestArea) continue;
      best = { display, visible };
      bestArea = area;
    }
  }
  if (best) {
    const foreground = screen.screenToDipRect(null, best.visible);
    if (foreground.width >= 170 && foreground.height >= 120) return { display: best.display, foreground };
  }
  return { display: screen.getDisplayNearestPoint(pointer), foreground: null };
}

export function perch({ area, foreground, pointer, mode, count, followSide }) {
  const gap = 4;
  const width = Math.min(136, Math.floor((area.width - 12 - (count - 1) * gap) / count));
  const height = Math.min(154, area.height);
  const step = width + gap;
  const footprint = width + (count - 1) * step;
  const edge = Math.round(height * .60);
  const left = area.x + 6;
  const right = area.x + area.width - 6;
  const bottom = area.y + area.height;
  if (mode === "follow") {
    const roomOnLeft = pointer.x - left;
    const roomOnRight = right - pointer.x;
    const required = 38 + footprint;
    const side = followSide === "left" && roomOnLeft >= required ? "left"
      : followSide === "right" && roomOnRight >= required ? "right"
      : roomOnLeft > roomOnRight ? "left" : "right";
    const onRight = side === "right";
    const lead = onRight ? pointer.x + 38 : pointer.x - 38 - width;
    const x = onRight ? Math.min(right - footprint, Math.max(left, lead))
      : Math.min(right - width, Math.max(left + footprint - width, lead));
    const y = Math.max(area.y, Math.min(bottom - height, pointer.y - height * .54));
    return {
      anchor: "roaming", edge: null, side, size: { width, height },
      positions: Array.from({ length: count }, (_, index) => ({
        x: Math.round(x + index * (onRight ? step : -step)), y: Math.round(y),
      })),
    };
  }
  const windowLeft = foreground && Math.max(left, foreground.x);
  const windowRight = foreground && Math.min(right, foreground.x + foreground.width - 8);
  const fitsTop = mode === "auto" && foreground && windowRight - windowLeft >= footprint &&
    foreground.y - edge >= area.y && foreground.y - edge + height <= bottom;
  const anchor = fitsTop ? "window" : mode === "top" ? "ceiling" : "desktop";
  const useLeft = pointer.x > right - Math.max(200, width * count + 30) &&
    pointer.y > bottom - 245 && anchor === "desktop";
  const start = fitsTop ? windowRight - width : useLeft ? left : right - width;
  const y = anchor === "ceiling" ? area.y : fitsTop ? foreground.y - edge : bottom - height;
  return {
    anchor, edge: fitsTop ? edge : null, size: { width, height },
    positions: Array.from({ length: count }, (_, index) => ({
      x: Math.round(start + index * (useLeft ? step : -step)), y: Math.round(y),
    })),
  };
}

export function stepFollower(position, target, elapsed, walking) {
  const dx = target.x - position.x;
  const dy = target.y - position.y;
  const distance = Math.hypot(dx, dy);
  if (distance <= (walking ? 2 : 10)) return { ...position, pace: 0 };
  const speed = Math.min(420, Math.max(29, distance * 5));
  const step = Math.min(distance, speed * Math.min(elapsed, .065));
  return {
    x: position.x + dx * step / distance,
    y: position.y + dy * step / distance,
    pace: Math.round(speed / 30) / 14,
  };
}
