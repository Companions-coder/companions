import assert from "node:assert/strict";
import { readFileSync } from "node:fs";
import test from "node:test";
import { approach, desktopLimits, directionOf, followTarget, patrolTarget,
  selectionFrom, steer, taskbarArea } from "../app/companion-motion.mjs";
import { characters } from "../app/characters.mjs";

const size = { width: 172, height: 172 };
const models = [{ id: "classic" }, { id: "gwen" }];

test("switching categories preserves the Spider-Man variant and reloads one selection", () => {
  const selected = selectionFrom({ category: "lord-ganesha", model: "gwen", mode: "guard" }, models, characters);
  assert.deepEqual(selected, { category: "bal-ganesh", model: "gwen", mode: "guard", visible: true });
  assert.deepEqual(selectionFrom({ ...selected, category: "spider-man" }, models, characters), {
    ...selected, category: "spider-man",
  });
  assert.equal(selectionFrom(selected, models, new Set()).category, "spider-man");
  assert.equal(selectionFrom({}, models, characters).model, "classic");
  assert.equal(selectionFrom({}, models, characters).mode, "follow");
});

test("an approaching pointer pauses movement before touching the visible body", () => {
  const position = { x: 100, y: 100 };
  const pointer = { x: 90, y: 170 };
  const target = { x: 600, y: 400 };
  assert.equal(approach({ ...position, ...size }, pointer, 0), false);
  const paused = approach({ ...position, ...size }, pointer);
  assert.equal(paused, true);
  assert.deepEqual(steer(position, target, 86, .03, paused), { ...position, speed: 0, direction: null });
  assert.ok(steer(position, target, 86, .03).x > position.x);
});

test("guard walks along the taskbar on a display with negative coordinates", () => {
  const display = {
    bounds: { x: -1920, y: -100, width: 1920, height: 1080 },
    workArea: { x: -1920, y: -100, width: 1920, height: 1040 },
  };
  const bars = [
    { x: 0, y: 1020, width: 1920, height: 60 },
    { x: -1920, y: 928, width: 1920, height: 52 },
  ];
  const limits = desktopLimits(taskbarArea(display, bars), size);
  assert.equal(limits.groundY, 928);
  const right = patrolTarget({ x: -900, y: limits.maxY }, limits, 1);
  assert.equal(right.y + size.height, 928);
  assert.equal(right.x, -178);
  const left = patrolTarget(right, limits, 1);
  assert.equal(left.facing, -1);
  assert.equal(left.x, -1914);
  assert.equal(patrolTarget(left, limits, -1).facing, 1);
  assert.deepEqual(taskbarArea(display, [bars[0], { ...bars[1], y: 979 }]), display.workArea);
});

test("follow slows near the target and emits all eight walking directions", () => {
  const limits = desktopLimits({ x: 0, y: 0, width: 1000, height: 700 }, size);
  const target = followTarget({ x: 995, y: 680 }, limits, size, 1);
  assert.equal(target.side, -1);
  assert.equal(target.y, 528);
  assert.ok(steer({ x: target.x - 5, y: target.y }, target, 86, .03).speed < 86);
  assert.deepEqual([[1, 0], [1, 1], [0, 1], [-1, 1], [-1, 0], [-1, -1], [0, -1], [1, -1]]
    .map(([x, y]) => directionOf(x, y)),
  ["right", "down-right", "down", "down-left", "left", "up-left", "up", "up-right"]);
});

test("legacy Ganesha preferences reopen directly on the new model and preserve placement", () => {
  const saved = { category: "lord-ganesha", model: "gwen", mode: "stay", visible: false, spot: { x: -421, y: 42 } };
  const restored = selectionFrom(saved, models, characters);
  assert.deepEqual(restored, { ...saved, category: "bal-ganesh" });
  assert.deepEqual(selectionFrom(restored, models, characters), restored);
  assert.equal(selectionFrom(saved, models, new Set()).category, "spider-man");
  assert.equal(characters.has("lord-ganesha"), false);
});

test("the desktop catalog offers only the three tiny suits and migrates earlier choices", () => {
  const collection = new URL("../models/spider-man/", import.meta.url);
  const catalog = JSON.parse(readFileSync(new URL("manifest.json", collection), "utf8"));
  assert.deepEqual(catalog.models.map(m => m.id), ["classic", "miles", "gwen"]);
  assert.deepEqual(catalog.models.map(m => m.signature), ["Web shooter", "Side kick", "Ballet spin"]);
  assert.deepEqual(catalog.models.map(m => m.trick), ["Spider landing", "Backflip", "Split leap"]);
  assert.equal(catalog.animations.point, undefined);
  for (const model of ["noir", "2099"]) {
    const saved = { category: "spider-man", model, mode: "stay", visible: true, spot: { x: 63, y: 97 } };
    assert.deepEqual(selectionFrom(saved, catalog.models, characters), { ...saved, model: "classic" });
  }
  for (const model of catalog.models) {
    const glb = readFileSync(new URL(model.file, collection));
    const data = JSON.parse(glb.subarray(20, 20 + glb.readUInt32LE(12)).toString());
    const names = data.animations.map(item => item.name);
    for (const action of ["walking", "sitting", "sit_down", "stand_up", "land", "dance", "wave", "hanging", "swinging", "signature", "trick", "sleep", "wake"]) {
      assert.ok(names.includes(action), model.name + " " + action);
    }
    assert.deepEqual(names.sort(), Object.keys(catalog.animations).sort());
    assert.ok(data.animations.every(animation => animation.channels.length > 0));
  }
});
