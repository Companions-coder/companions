// Desktop coordinates are in device-independent pixels on the active display.
const clamp = (value, min, max) => Math.max(min, Math.min(max, value));

export function seatOnBar(limits, bounds, size, x) {
  const available = Math.max(0, bounds.y + bounds.height - limits.groundY);
  const drop = Math.min(Math.round(size.height * .171), available);
  return { x, y: limits.maxY + drop, edge: size.height - drop };
}

export function seatOnWindow(limits, frame, size) {
  if (!frame || frame.height < 120) return null;
  const left = Math.max(frame.x, limits.minX);
  const right = Math.min(frame.x + frame.width, limits.maxX + size.width);
  const edge = Math.round(size.height * .825);
  const y = frame.y - edge;
  if (y < limits.minY || y > limits.maxY || right - left < size.width * .8) return null;
  // Keep the title bar buttons accessible, even on narrow windows.
  const x = clamp(right - size.width * .5 - Math.min(150, (right-left)*.46),
    limits.minX, limits.maxX);
  return { x: Math.round(x), y, edge };
}

export function webCorner(limits, x) {
  const left = x <= (limits.minX + limits.maxX) / 2;
  return { x: left ? limits.minX : limits.maxX, y: limits.minY, side: left ? "left" : "right" };
}

export function webFlight(from, to, limits, size, now) {
  const distance = Math.hypot(to.x-from.x, to.y-from.y);
  const direction = to.x >= from.x ? 1 : -1;
  // Keep a fixed, click-through surface for the entire arc. Only the small
  // WebGL canvas moves inside it, so the strand can stay attached overhead.
  const x = Math.floor(Math.min(from.x, to.x));
  const y = limits.minY;
  const span = Math.abs(to.x-from.x);
  const lift = Math.min(distance*.32, size.height*1.36, .87*(Math.min(from.y,to.y)-y));
  const bottom = Math.max(from.y,to.y);
  const room = Math.min(size.height*.74, span*.18, limits.maxY-bottom);
  const bounds = { x, y, width: Math.ceil(span + size.width + Math.min(from.x,to.x)-x),
    height: Math.ceil(bottom + room - y + size.height) };
  const anchor = Math.round((from.x + to.x)/2 + size.width*(.5+direction*.21) - x);
  // While the line is taut, the hand follows the underside of a circle.
  // Reduce the arc for a steep climb and keep room for the landing.
  const radius = Math.max(span*.5, (from.y+to.y)*.5-y-lift+size.height*.45);
  const sag = Math.min(radius - Math.sqrt(Math.max(0,radius*radius-(span*.5)**2)),
    lift*.78+room, size.height*.87) * (span/Math.max(1,distance))**2;
  return { from, to, bounds, direction, anchor, lift, sag, now, size: size.width,
    duration: Math.round(clamp(760 + distance*.76, 860, 1780)) };
}

export function sampleFlight(flight, now) {
  const { from, to, bounds, direction, anchor, lift, sag, duration, size } = flight;
  const progress = clamp((now - flight.now)/duration, 0, 1);
  const t = clamp((progress-.12)/.86, 0, 1);
  const u = .5-.5*Math.cos(Math.PI*t);
  const x = from.x + (to.x-from.x)*u;
  const baseline = from.y + (to.y-from.y)*u;
  // Compress, jump to catch the strand, swing through, then release.
  const jump = Math.min(1,t/.23,(1-t)/.23);
  const climb = Math.min(Math.abs(to.y-from.y)*.27, size*.75, (baseline-bounds.y)*.8);
  const rise = Math.max(lift,climb) * (1-(1-jump)**2);
  const arc = Math.sin(Math.PI*clamp((t-.22)/.56,0,1))**2;
  const y = baseline - rise + sag*arc;
  return { x, y, done: progress >= 1, view: {
    x: Math.round(x-bounds.x), y: Math.round(y-bounds.y),
    size, direction, progress, anchor, duration,
  } };
}
