import assert from "node:assert/strict";
import { readFileSync } from "node:fs";
import test from "node:test";
import eve from "../models/eve/manifest.json" with { type: "json" };
import { selectionFrom } from "../app/companion-motion.mjs";

test("EVE preserves the selected Spider-Man variant and falls back when its asset is missing", () => {
  const models = [{ id: "classic" }, { id: "gwen" }];
  const saved = { category: "eve", model: "gwen", mode: "sit" };
  assert.deepEqual(selectionFrom(saved, models, new Set(["eve"])), { ...saved, visible: true });
  assert.equal(selectionFrom(saved, models, new Set()).category, "spider-man");
  assert.equal(selectionFrom(saved, models, new Set()).model, "gwen");
});

test("EVE's GLB contains every desktop clip and retains the head and arm transforms in its rest pose", () => {
  const glb = readFileSync(new URL(`../models/eve/${eve.file}`, import.meta.url));
  const gltf = JSON.parse(glb.subarray(20, 20 + glb.readUInt32LE(12)));
  const node = name => gltf.nodes.find(item => item.name === name);
  assert.ok(node("Head").translation?.[1] > 1.4);
  assert.ok(node("Shoulder.L").rotation?.[2] > .1);
  assert.ok(node("Shoulder.R").rotation?.[2] < -.1);
  assert.deepEqual(gltf.animations.map(clip => clip.name).sort(), Object.keys(eve.animations).sort());
  for (const clip of gltf.animations) {
    assert.ok(clip.channels.some(channel => channel.target.path === "rotation"), clip.name);
    assert.equal(clip.channels.filter(channel => channel.target.path === "weights").length, 2, clip.name);
  }
  assert.equal(eve.animations[eve.animations.sleep_enter.next].loop, true);
  assert.ok(gltf.images.every(image => Number.isInteger(image.bufferView)));
});
