import assert from "node:assert/strict";
import { readFileSync } from "node:fs";
import test from "node:test";
import { AnimationMixer, Box3, Texture, Vector3 } from "three";
import { GLTFLoader } from "three/addons/loaders/GLTFLoader.js";
import { robots } from "../app/robots.mjs";

async function loadRobot() {
  const file = readFileSync(new URL("../models/wall-e/wall-e.glb", import.meta.url));
  const json = JSON.parse(file.subarray(20, 20 + file.readUInt32LE(12)));
  assert.ok(json.images.length && json.images.every(img => Number.isInteger(img.bufferView)));
  // Decode the original GLB and substitute only the unavailable browser JPEG decoder.
  const loader = new GLTFLoader().register(() => ({
    name: "HeadlessTexture",
    loadTexture: async () => new Texture(),
  }));
  const { scene, animations } = await loader.parseAsync(
    file.buffer.slice(file.byteOffset, file.byteOffset + file.length), "");
  const mixer = new AnimationMixer(scene);
  const node = name => scene.getObjectByName(name);
  const point = name => node(name).getWorldPosition(new Vector3());
  function play(name) {
    mixer.stopAllAction();
    const clip = animations.find(a => a.name === name);
    mixer.clipAction(clip).play();
    return phase => {
      mixer.setTime(phase * clip.duration);
      scene.updateMatrixWorld(true);
    };
  }
  return { node, point, play, animations };
}

test("WALL·E drives both continuous belts backwards at ground contact", async () => {
  const { point, play, animations } = await loadRobot();
  const drive = play("walking");
  const clip = animations.find(a => a.name === "walking");
  const spec = robots.get("wall-e");
  for (const side of ["L", "R"]) {
    const links = Array.from({ length: 34 }, (_, i) => "Link" + side + String(i).padStart(2, "0"));
    drive(.02);
    const before = point(links[1]);
    drive(.12);
    const after = point(links[1]);
    assert.ok(Math.abs(before.y - after.y) < .001);
    const speed = (before.z - after.z) * 172 / 2.2 * .94 * Math.sin(spec.walkAngle) / (.1 * clip.duration);
    assert.ok(Math.abs(speed - spec.walkSpeed) < 1, "expected backwards tread speed, got " + speed);
    for (let i = 0; i < 90; i++) {
      drive(i / 90);
      const loop = links.map(point);
      for (const [j, center] of loop.entries()) {
        const step = center.distanceTo(loop[(j + 1) % loop.length]);
        assert.ok(step > .085 && step < .096, "closed track at " + links[j]);
      }
    }
  }
});

test("WALL·E stows each prop, folds for sleep and lands on both tracks", async () => {
  const { node, play, point } = await loadRobot();
  for (const [clip, prop] of [["seedling", "Planter"], ["compact", "Bale"]]) {
    const at = play(clip);
    for (const t of [0, .999]) {
      at(t);
      assert.ok(point(prop).z < .38);
      assert.ok(node("Hatch").quaternion.angleTo(node("Drive").quaternion) < .01);
    }
    at(.5);
    assert.ok(point(prop).y > 1 && point(prop).z > .8);
    assert.ok(node(prop).scale.x > .9);
    assert.ok(point("WristL").x < point(prop).x && point("WristR").x > point(prop).x);
  }
  play("idle")(0);
  const headHeight = point("Head").y;
  play("sleep")(.5);
  assert.ok(headHeight - point("Head").y > .2);
  const jump = play("jump");
  for (const foot of ["FootL", "FootR"]) {
    jump(0);
    const floor = point(foot).y;
    jump(.43);
    assert.ok(point(foot).y > floor + .09);
    jump(.99);
    assert.ok(Math.abs(point(foot).y - floor) < .001);
  }
});

test("WALL·E has broad raised treads and full-size wheel faces", async () => {
  const { node, play } = await loadRobot();
  play("idle")(0);
  const size = name => new Box3().setFromObject(node(name), true).getSize(new Vector3());
  for (const side of ["L", "R"]) {
    const pad = size("Link" + side + "01");
    assert.ok(pad.x >= .37, "tread width " + pad.x);
    assert.ok(pad.y >= .065, "tread depth " + pad.y);
    assert.ok(size("Roller" + side + "1").y > .44);
  }
});

test("sleep parks both tracks under the case and brings the grippers in", async () => {
  const { node, play, point } = await loadRobot();
  const sample = play("sleep");
  for (const t of [0, .5, .999]) {
    sample(t);
    for (const side of ["L", "R"]) {
      const box = new Box3().setFromObject(node("Track" + side), true);
      const extent = Math.max(Math.abs(box.min.x), Math.abs(box.max.x));
      assert.ok(extent < .48, "sleep track sticks out to " + extent);
      assert.ok(Math.abs(box.min.y) < .009, "bad floor contact " + box.min.y);
      assert.ok(Math.abs(point("Wrist" + side).x) < .42);
    }
    assert.ok(point("Head").y < 1.49, "head should settle on the case");
  }
});

test("the suspension folds without breaking a belt and both shutters meet on sleep", async () => {
  const { node, point, play } = await loadRobot();
  for (const clip of ["sleep_enter", "wake"]) {
    const at = play(clip);
    for (let i = 0; i <= 50; i++) {
      at(i / 50 * .99999);
      for (const side of ["L", "R"]) {
        const links = Array.from({ length: 34 }, (_, j) => point("Link" + side + String(j).padStart(2, "0")));
        for (const [j, center] of links.entries()) {
          const gap = center.distanceTo(links[(j + 1) % links.length]);
          assert.ok(gap > .085 && gap < .097, clip + " link " + j + " spacing " + gap);
        }
        assert.ok(Math.abs(links[0].y - .03) < .0001);
        if (i === 0 || i === 50) {
          const closed = (clip === "wake") === (i === 0);
          const upper = node("Upper" + side);
          const lower = node("Lower" + side);
          assert.ok(upper.position.distanceTo(lower.position) < .001);
          const opening = upper.quaternion.angleTo(lower.quaternion);
          assert.ok(closed ? opening < .01 : opening > 2.5, clip + " eyelids " + opening);
          const stance = Math.abs(point("Track" + side).x);
          assert.ok(closed ? stance < .22 : stance > .68, clip + " track position " + stance);
        }
      }
    }
  }
});
