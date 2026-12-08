import assert from "node:assert/strict";
import { test } from "node:test";
import { foregroundDisplay, perch, stepFollower } from "../app/desktop.mjs";

test("a window spanning two monitors uses its largest physical intersection before scaling", () => {
  const left = { id: 1, bounds: { x: -1600, y: 0, width: 1600, height: 900 } };
  const right = { id: 2, bounds: { x: 0, y: 0, width: 1600, height: 900 } };
  const converted = [];
  const screen = {
    getAllDisplays: () => [left, right],
    dipToScreenRect: (_, rect) => rect.x < 0 ? rect : { ...rect, width: 2400, height: 1350 },
    screenToDipRect: (_, rect) => {
      converted.push(rect);
      assert.ok(rect.x >= 0, "only the portion on the selected monitor is scaled");
      return Object.fromEntries(Object.entries(rect).map(([key, value]) => [key, Math.round(value / 1.5)]));
    },
    getDisplayNearestPoint: () => left,
  };

  const result = foregroundDisplay(screen, { x: -500, y: 260, width: 1150, height: 600 }, { x: -900, y: 460 });
  assert.equal(result.display.id, right.id);
  assert.deepEqual(converted, [{ x: 0, y: 260, width: 650, height: 600 }]);
  assert.deepEqual(result.foreground, { x: 0, y: 173, width: 433, height: 400 });
});

test("offscreen and tiny foreground windows yield to the cursor display", () => {
  const display = { id: 1, bounds: { x: 0, y: 0, width: 900, height: 600 } };
  const screen = {
    getAllDisplays: () => [display],
    dipToScreenRect: (_, rect) => rect,
    screenToDipRect: (_, rect) => rect,
    getDisplayNearestPoint: point => {
      assert.deepEqual(point, { x: 400, y: 200 });
      return display;
    },
  };
  for (const rect of [{ x: -300, y: -200, width: 80, height: 90 }, { x: 10, y: 50, width: 80, height: 90 }]) {
    assert.deepEqual(foregroundDisplay(screen, rect, { x: 400, y: 200 }), { display, foreground: null });
  }
});

test("five characters fit a narrow work area with negative coordinates", () => {
  const area = { x: -600, y: -490, width: 500, height: 400 };
  const rightAligned = perch({ area, foreground: null, pointer: { x: -565, y: -450 }, mode: "bottom", count: 5 });
  const leftAligned = perch({ area, foreground: null, pointer: { x: -130, y: -120 }, mode: "bottom", count: 5 });
  assert.equal(rightAligned.positions.length, 5);
  assert.ok(rightAligned.positions[0].x > rightAligned.positions[4].x);
  assert.ok(leftAligned.positions[0].x < leftAligned.positions[4].x);
  for (const layout of [rightAligned, leftAligned]) {
    for (const point of layout.positions) {
      assert.ok(point.x >= area.x && point.x + layout.size.width <= area.x + area.width);
      assert.ok(point.y >= area.y && point.y + layout.size.height <= area.y + area.height);
    }
  }
});

test("following a cursor places the cast inside its work area without covering the pointer when there is room", () => {
  const area = { x: -1000, y: -50, width: 1000, height: 684 };
  for (const pointer of [{ x: -950, y: -50 }, { x: -42, y: 615 }]) {
    const layout = perch({ area, foreground: null, pointer, mode: "follow", count: 3 });
    assert.equal(layout.anchor, "roaming");
    assert.equal(layout.edge, null);
    for (const { x, y } of layout.positions) {
      const right = x + layout.size.width;
      assert.ok(x >= area.x && right <= area.x + area.width);
      assert.ok(y >= area.y && y + layout.size.height <= area.y + area.height);
      assert.ok(pointer.x < x || pointer.x >= right);
    }
  }
});

test("the follower keeps its side across the screen center until it runs out of room", () => {
  const area = { x: 0, y: 0, width: 1200, height: 800 };
  const place = pointer => perch({ area, pointer, mode: "follow", count: 1, followSide: "right" });
  assert.equal(place({ x: 590, y: 400 }).side, "right");
  assert.equal(place({ x: 625, y: 400 }).side, "right");
  assert.equal(place({ x: 1190, y: 400 }).side, "left");
});

test("the follower walks in bounded steps and settles without moving for small cursor shifts", () => {
  const start = { x: 50, y: 300 };
  assert.equal(stepFollower(start, { x: 58, y: 300 }, .032, false).pace, 0);
  const far = stepFollower(start, { x: 700, y: 300 }, 1, false);
  assert.ok(far.x > 50 && far.x < 80, "a delayed tick cannot teleport the character");
  const close = stepFollower(start, { x: 65, y: 300 }, .032, true);
  assert.ok(close.pace < far.pace);
  assert.equal(stepFollower(start, { x: 51, y: 300 }, .032, true).pace, 0);
});

test("window perches line up with the visible edge and fall back if the cast cannot fit", () => {
  const area = { x: -1000, y: 40, width: 1000, height: 700 };
  const foreground = { x: -380, y: 210, width: 500, height: 390 };
  const pointer = { x: -120, y: 285 };
  const layout = perch({ area, foreground, pointer, mode: "auto", count: 2 });
  assert.equal(layout.anchor, "window");
  assert.ok(layout.edge >= 0 && layout.edge < layout.size.height);
  for (const position of layout.positions) {
    assert.equal(position.y + layout.edge, foreground.y);
    assert.ok(position.x >= foreground.x);
    assert.ok(position.x + layout.size.width <= area.x + area.width);
    assert.ok(position.y + layout.size.height <= area.y + area.height);
  }
  const widerCast = perch({ area, foreground, pointer, mode: "auto", count: 3 });
  assert.equal(widerCast.anchor, "desktop");
  assert.equal(widerCast.edge, null);
  assert.equal(widerCast.positions.length, 3);
});
