export const modes = ["follow", "sit", "guard", "stay"];
export const sizeOptions = [60, 80, 100];

export function movementPhase(category, speed, seated) {
  if (speed) return category === "eve" ? "glide" : "walking";
  return seated ? "sitting" : "idle";
}

// A running transition can finish before another clip in the same posture.
// A clamped final frame must yield immediately to the requested clip.
export function postureClip(motion, from, next, running = false) {
  const prior = motion?.[from];
  if (!motion?.stand_up || !prior) return next;
  const seated = Boolean(motion[next]?.seated);
  if (Boolean(prior.seated) !== seated) return seated ? "sit_down" : "stand_up";
  return prior.transition && running ? null : next;
}

export function dragTarget(start, pointer) {
  const dx = pointer.x - start.pointer.x;
  const dy = pointer.y - start.pointer.y;
  if (!start.moved && Math.hypot(dx, dy) < 5) return null;
  return { x: start.position.x + dx, y: start.position.y + dy };
}

export function overlaySize(percent) {
  const side = Math.round(172 * (sizeOptions.includes(percent) ? percent : 100) / 100);
  return { width: side, height: side };
}

export function resizePosition(position, before, after) {
  return {
    x: position.x + (before.width - after.width) / 2,
    y: position.y + before.height - after.height,
  };
}

export function selectionFrom(saved, models, available) {
  const category = saved?.category === "lord-ganesha" ? "bal-ganesh" : saved?.category;
  return {
    category: available.has(category) ? category : "spider-man",
    model: models.some(model => model.id === saved?.model) ? saved.model : models[0].id,
    mode: modes.includes(saved?.mode) ? saved.mode : "follow",
    visible: saved?.visible !== false,
    ...(saved?.mode === "stay" && Number.isFinite(saved.spot?.x) && Number.isFinite(saved.spot?.y)
      ? { spot: { x: saved.spot.x, y: saved.spot.y } } : {}),
  };
}

export function directionOf(dx, dy) {
  return ["right", "down-right", "down", "down-left", "left", "up-left", "up", "up-right"]
    [(Math.round(Math.atan2(dy, dx) / (Math.PI / 4)) + 8) % 8];
}

export function approach(bounds, pointer, margin = 14) {
  return pointer.x >= bounds.x - margin && pointer.x < bounds.x + bounds.width + margin &&
    pointer.y >= bounds.y - margin && pointer.y < bounds.y + bounds.height + margin;
}

const clamp = (value, min, max) => Math.min(max, Math.max(min, value));

export function desktopLimits(workArea, box) {
  const minX = workArea.x;
  const maxX = Math.max(minX, workArea.x + workArea.width - box.width);
  const groundY = workArea.y + workArea.height;
  const minY = workArea.y;
  const maxY = Math.max(minY, groundY - box.height);
  return { minX, maxX, minY, maxY, groundY };
}

export function taskbarArea(display, taskbars) {
  const { bounds, workArea } = display;
  const bottom = bounds.y + bounds.height;
  const taskbar = taskbars.find(bar => bar.width >= bounds.width * .7 &&
    bar.x < bounds.x + bounds.width && bar.x + bar.width > bounds.x &&
    bar.y > bounds.y + bounds.height * .7 && bar.y < bottom - 8 &&
    bar.y + bar.height >= bottom - 4);
  return taskbar ? { ...workArea, height: taskbar.y - workArea.y } : workArea;
}

export function patrolTarget(position, limits, facing) {
  const left = Math.min(limits.maxX, limits.minX + 6);
  const right = Math.max(left, limits.maxX - 6);
  const next = position.x >= right - 1 ? -1 : position.x <= left + 1 ? 1 : facing;
  return { x: next === 1 ? right : left, y: limits.maxY, facing: next };
}

export function followTarget(pointer, limits, box, previousSide) {
  const offset = Math.round(box.width * .57);
  const right = pointer.x + offset - box.width / 2;
  const left = pointer.x - offset - box.width / 2;
  const side = previousSide === 1 && right <= limits.maxX ? 1
    : previousSide === -1 && left >= limits.minX ? -1
      : right <= limits.maxX ? 1 : -1;
  return {
    x: clamp(side === 1 ? right : left, limits.minX, limits.maxX),
    y: clamp(pointer.y - box.height * .62, limits.minY, limits.maxY),
    side,
  };
}

export function steer(position, target, speed, delta, paused = false) {
  const dx = target.x - position.x;
  const dy = target.y - position.y;
  const distance = Math.hypot(dx, dy);
  if (paused || distance < 1 || delta <= 0) return { ...position, speed: 0, direction: null };
  const pace = Math.min(speed, Math.max(speed * .32, distance * 4.5));
  const step = Math.min(distance, pace * Math.min(delta, .06));
  return { x: position.x + dx / distance * step, y: position.y + dy / distance * step,
    speed: pace, direction: directionOf(dx, dy) };
}
