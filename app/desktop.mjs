import koffi from "koffi";

export function observeForeground() {
  if (process.platform !== "win32") return () => null;
  try {
    const user = koffi.load("user32.dll");
    const rectType = koffi.struct({ left: "int32", top: "int32", right: "int32", bottom: "int32" });
    const foreground = user.func("__stdcall", "GetForegroundWindow", "void *", []);
    const windowRect = user.func("__stdcall", "GetWindowRect", "int32", ["void *", koffi.out(koffi.pointer(rectType))]);
    const minimized = user.func("__stdcall", "IsIconic", "int32", ["void *"]);
    const rectSize = koffi.sizeof(rectType);
    let frameBounds;
    try {
      const desktop = koffi.load("dwmapi.dll");
      frameBounds = desktop.func("__stdcall", "DwmGetWindowAttribute", "int32",
        ["void *", "uint32", koffi.out(koffi.pointer(rectType)), "uint32"]);
    } catch {}
    return () => {
      const handle = foreground();
      if (!handle || minimized(handle)) return null;
      const bounds = {};
      // DWMWA_EXTENDED_FRAME_BOUNDS uses physical pixels and excludes resize borders.
      if (frameBounds?.(handle, 9, bounds, rectSize) !== 0 && !windowRect(handle, bounds)) return null;
      return {
        x: bounds.left, y: bounds.top, width: bounds.right - bounds.left, height: bounds.bottom - bounds.top,
      };
    };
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

export function perch({ area, foreground, pointer, mode, count }) {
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
    const onRight = pointer.x - left < right - pointer.x;
    const lead = onRight ? pointer.x + 38 : pointer.x - 38 - width;
    const x = onRight ? Math.min(right - footprint, Math.max(left, lead))
      : Math.min(right - width, Math.max(left + footprint - width, lead));
    const y = Math.max(area.y, Math.min(bottom - height, pointer.y - height * .54));
    return {
      anchor: "roaming", edge: null, size: { width, height },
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
