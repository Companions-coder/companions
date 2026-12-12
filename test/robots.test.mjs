import assert from "node:assert/strict";
import { readFileSync } from "node:fs";
import test from "node:test";
import { AnimationMixer, Vector3 } from "three";
import { GLTFLoader } from "three/addons/loaders/GLTFLoader.js";
import { desktopLimits, dragTarget, movementPhase, overlaySize, resizePosition,
  selectionFrom, sizeOptions } from "../app/companion-motion.mjs";
import { robots } from "../app/robots.mjs";

test("a short click stays a click and dragging preserves the grab offset across displays", () => {
  const start = { position: { x: 100, y: 200 }, pointer: { x: 160, y: 282 } };
  assert.equal(dragTarget(start, { x: 158, y: 284 }), null);
  const spot = dragTarget(start, { x: -360, y: 154 });
  assert.deepEqual(spot, { x: -420, y: 72 });
  assert.deepEqual(dragTarget({ ...start, moved: true }, start.pointer), start.position);
  const saved = { category: "eve", model: "classic", mode: "stay", visible: true, spot };
  const restore = change => selectionFrom({ ...saved, ...change }, [{ id: "classic" }], robots);
  assert.deepEqual(restore(), saved);
  assert.equal(restore({ mode: "follow" }).spot, undefined);
  assert.equal(restore({ spot: { x: null, y: 23 } }).spot, undefined);
});

test("sizes stop at 100% and old oversize preferences use the default", () => {
  assert.deepEqual(sizeOptions, [60, 80, 100]);
  assert.deepEqual(overlaySize(200), overlaySize(100));
});

test("EVE glides and each robot offers its own gestures", () => {
  assert.equal(movementPhase("eve", 86, false), "glide");
  assert.equal(robots.get("eve").animations.glide.loop, true);
  assert.equal(robots.get("eve").animations.walking, undefined);
  for (const [id, robot] of robots) {
    const unique = Object.entries(robot.animations).filter(([name, clip]) =>
      clip.label && [...robots].every(([other, spec]) => other === id || !spec.animations[name]));
    assert.ok(unique.length >= 2, id);
  }
});

test("BB-8's signal clears the shell and retracts after the thumbs up", async () => {
  const file = readFileSync(new URL("../models/bb-8/bb-8.glb", import.meta.url));
  const { scene, animations } = await new GLTFLoader().parseAsync(
    file.buffer.slice(file.byteOffset, file.byteOffset + file.length), "");
  const mixer = new AnimationMixer(scene);
  const approval = animations.find(clip => clip.name === "approval");
  mixer.clipAction(approval).play();
  const signal = scene.getObjectByName("Signal");
  function leftEdge(phase) {
    mixer.setTime(phase * approval.duration);
    scene.updateMatrixWorld(true);
    const point = new Vector3();
    let edge = Infinity;
    signal.traverse(mesh => {
      if (!mesh.isMesh) return;
      for (let i = 0; i < mesh.geometry.attributes.position.count; i++) {
        edge = Math.min(edge, mesh.getVertexPosition(i, point).applyMatrix4(mesh.matrixWorld).x);
      }
    });
    return edge;
  }
  assert.ok(leftEdge(0) > -.62);
  assert.ok(leftEdge(.5) < -.85);
  assert.ok(leftEdge(.99) > -.62);
});

for (const id of ["small-hero", "big-hero"]) {
  test(id + " swings each lifted foot forward and keeps raised hands inside the overlay", async () => {
    const file = readFileSync(new URL(`../models/${id}/${id}.glb`, import.meta.url));
    const { scene, animations } = await new GLTFLoader().parseAsync(
      file.buffer.slice(file.byteOffset, file.byteOffset + file.length), "");
    const mixer = new AnimationMixer(scene);
    const play = name => {
      mixer.stopAllAction();
      const clip = animations.find(item => item.name === name);
      mixer.clipAction(clip).play();
      return time => {
        mixer.setTime(clip.duration * time);
        scene.updateMatrixWorld(true);
      };
    };
    const walk = play("walking");
    for (const side of ["L", "R"]) {
      const foot = scene.getObjectByName("Foot" + side);
      const sample = phase => {
        walk((phase + (side === "R" ? .5 : 0)) % 1);
        return foot.localToWorld(new Vector3(0, id === "small-hero" ? -.30 : -.48, .03));
      };
      // glTF faces +Z here. Forward travel happens on the airborne half of the stride.
      assert.ok(sample(.75).y > sample(.25).y + .05, side + " lift");
      assert.ok(sample(.875).z > sample(.625).z + .2, side + " swing");
      assert.ok(sample(.125).z > sample(.375).z + .1, side + " stance");
    }
    const point = new Vector3();
    for (const clip of ["wave", "happy", "dance", "wake", id === "big-hero" ? "fist_bump" : "peek"]) {
      const at = play(clip);
      for (let i = 0; i < 90; i++) {
        at(i / 90);
        for (const side of ["L", "R"]) {
          const hand = scene.getObjectByName("Palm" + side);
          for (let j = 0; j < hand.geometry.attributes.position.count; j++) {
            hand.getVertexPosition(j, point).applyMatrix4(hand.matrixWorld);
            if (Math.abs(point.x) >= 1.1) assert.fail(clip + " clips hand " + side + " at sample " + i);
          }
        }
      }
    }
  });
}

test("resizing preserves the bottom center across a taskbar on a secondary display", () => {
  const work = { x: -1920, y: 0, width: 1920, height: 1040 };
  const original = overlaySize(100);
  const position = { x: -1200, y: desktopLimits(work, original).maxY };
  assert.deepEqual(overlaySize(undefined), original);
  assert.deepEqual(overlaySize(0), original);
  for (const percent of sizeOptions) {
    const size = overlaySize(percent);
    const next = resizePosition(position, original, size);
    assert.equal(next.x + size.width / 2, position.x + original.width / 2);
    assert.equal(next.y, desktopLimits(work, size).maxY);
    assert.deepEqual(resizePosition(next, size, original), position);
  }
});

test("all robot menu entries resolve to local animations and restore the user's previous variant", () => {
  for (const [category, robot] of robots) {
    const saved = { category, model: "gwen", mode: "guard", visible: true };
    const variants = [{ id: "classic" }, { id: "gwen" }];
    assert.deepEqual(selectionFrom(saved, variants, robots), saved);
    assert.equal(selectionFrom(saved, variants, new Set()).category, "spider-man");
    const file = readFileSync(new URL(`../models/${category}/${robot.file}`, import.meta.url));
    const data = JSON.parse(file.subarray(20, 20 + file.readUInt32LE(12)));
    assert.deepEqual(data.animations.map(clip => clip.name).sort(), Object.keys(robot.animations).sort());
    assert.ok(data.buffers.every(buffer => !buffer.uri));
    for (const clip of data.animations) {
      const animated = clip.channels.map(channel => data.nodes[channel.target.node].name);
      assert.ok(animated.includes("Head"), category + " " + clip.name);
      if (category === "bb-8") assert.ok(animated.includes("Mount"));
      if (category.endsWith("-hero")) {
        assert.ok(animated.includes("HipL") && animated.includes("HipR"));
        assert.ok(animated.includes("ArmL") && animated.includes("ArmR"));
      }
    }
  }
});
