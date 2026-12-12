import assert from "node:assert/strict";
import { readFileSync } from "node:fs";
import test from "node:test";
import { AnimationMixer, Box3, LoopOnce, Quaternion, Vector3 } from "three";
import { GLTFLoader } from "three/addons/loaders/GLTFLoader.js";
import { characters } from "../app/characters.mjs";

const entry = characters.get("baby-groot");
const bytes = readFileSync(new URL("../models/baby-groot/" + entry.file, import.meta.url));
// The Node test environment has no image decoder. Exercise the GLB's geometry,
// clip bindings and interpolation directly, leaving image decoding to Electron.
const loader = new GLTFLoader().register(() => ({ name: "geometry", loadTexture: async () => null }));
const { scene, animations } = await loader.parseAsync(
  bytes.buffer.slice(bytes.byteOffset, bytes.byteOffset + bytes.length), "");
const node = name => scene.getObjectByName(name);
const mixer = new AnimationMixer(scene);

function play(name) {
  mixer.stopAllAction();
  const clip = animations.find(clip => clip.name === name);
  const action = mixer.clipAction(clip).setLoop(LoopOnce, 1).play();
  action.clampWhenFinished = true;
  return fraction => {
    mixer.setTime(clip.duration * fraction);
    scene.updateMatrixWorld(true);
  };
}

test("Baby Groot has embedded bark maps, bound menu actions and continuous loops", () => {
  const gltf = JSON.parse(bytes.subarray(20, 20 + bytes.readUInt32LE(12)));
  assert.ok(gltf.images.length >= 2 && gltf.images.every(image => Number.isInteger(image.bufferView)));
  assert.ok(gltf.materials.some(m => m.normalTexture && m.pbrMetallicRoughness.baseColorTexture));
  assert.deepEqual(animations.map(c => c.name).sort(), Object.keys(entry.animations).sort());
  for (const clip of animations) {
    assert.ok(clip.validate() && clip.duration > 0);
    for (const track of clip.tracks) {
      assert.ok(node(track.name.split(".")[0]), track.name);
      if (!entry.animations[clip.name].loop) continue;
      const width = track.getValueSize();
      for (let i = 0; i < width; ++i) {
        assert.ok(Math.abs(track.values[i] - track.values.at(i - width)) < .00001,
          clip.name + " loop " + track.name);
      }
    }
  }
});

test("standing clips plant a foot, prone clips stay supported and neither dress clips through the ground", () => {
  const foot = ["FootL", "FootR"].map(node);
  const box = new Box3();
  for (const clip of animations) {
    const sample = play(clip.name);
    const frames = Math.round(clip.duration * 24);
    const supports = entry.animations[clip.name].floor ? [node("Hips")] : foot;
    for (let f = 0; f <= frames; ++f) {
      sample(f / frames);
      const bottom = Math.min(...supports.map(part => box.setFromObject(part, true).min.y));
      if (clip.name === "serenade" || clip.name === "curtsy") {
        assert.ok(box.setFromObject(node("BloomGown"), true).min.y >= -.0005, clip.name + " hem " + f);
      }
      assert.ok(Math.abs(bottom) < .0005, clip.name + " frame " + f + " floor " + bottom);
    }
  }
});

test("the walking cycle alternates planted feet and matches desktop travel", () => {
  const sample = play("walking");
  const left = node("FootL"), right = node("FootR");
  const v = new Vector3();
  sample(0);
  const start = left.getWorldPosition(v).z;
  sample(.25);
  assert.ok(left.getWorldPosition(v).y + .06 < right.getWorldPosition(v).y);
  sample(.5);
  const stride = start - left.getWorldPosition(v).z;
  const duration = animations.find(c => c.name === "walking").duration;
  assert.ok(Math.abs(2 * stride * 172 / 2.2 / duration - entry.walkSpeed) < .01);
  sample(.75);
  assert.ok(right.getWorldPosition(v).y + .06 < left.getWorldPosition(v).y);
});

test("the wave keeps the wrist attached without an end-of-wave flip", () => {
  const sample = play("wave");
  const wrist = node("HandL"), elbow = node("ElbowL");
  const previous = new Quaternion();
  const frames = Math.round(animations.find(clip => clip.name === "wave").duration * 24);
  for (let f = 0; f <= frames; ++f) {
    sample(f / frames);
    if (f) assert.ok(previous.angleTo(wrist.quaternion) < .32, "wrist frame " + f);
    previous.copy(wrist.quaternion);
    const hand = wrist.getWorldPosition(new Vector3());
    const forearm = hand.distanceTo(elbow.getWorldPosition(new Vector3()));
    assert.ok(Math.abs(forearm - .2376) < .002);
    if (f === frames / 2) {
      assert.ok(hand.y > position("Head").y);
      assert.ok(morph("HandL", "Spread") > .95);
      assert.ok(position("FootL").x - position("FootR").x > .39);
    }
  }
});

function position(name) {
  return node(name).getWorldPosition(new Vector3());
}

function morph(name, shape) {
  let value;
  node(name).traverse(child => {
    const index = child.morphTargetDictionary?.[shape];
    if (index !== undefined) value = child.morphTargetInfluences[index];
  });
  assert.notEqual(value, undefined, name + " " + shape);
  return value;
}

test("leaf hemlines, flower and expressions match the selected action", () => {
  for (const name of ["sleep", "lounge", "gift", "leaf_dance", "curtsy", "serenade", "idle"]) {
    play(name)(.5);
    const gown = name === "curtsy" || name === "serenade";
    assert.equal(node("Gift").scale.x > .99, name === "gift");
    assert.equal(node("Canopy").scale.x > .99, gown || name === "leaf_dance");
    assert.equal(node("BloomGown").scale.x > .99, gown);
    assert.equal(node("BloomSkirt").scale.x > .99, name === "leaf_dance");
    assert.equal(morph("Smile", "Round") > .7, name === "serenade");
    for (const side of ["L", "R"]) {
      const closed = ["sleep", "leaf_dance", "serenade"].includes(name);
      assert.equal(morph("Blink" + side, "Close") > .98, closed, name);
    }
  }
});

test("dance balances on alternating legs with the higher palm on the lifted side", () => {
  const sample = play("dance");
  for (const [time, lifted, planted] of [[.27, "R", "L"], [.69, "L", "R"]]) {
    sample(time);
    assert.ok(position("Foot" + lifted).y > position("Foot" + planted).y + .2);
    assert.ok(position("Hand" + lifted).y > position("Hand" + planted).y + .23);
    assert.ok(morph("Hand" + lifted, "Spread") > .9);
    assert.ok(morph("Smile", "Laugh") > .6);
  }
});

test("sleep eases onto the belly, keeps the cheek against the palm and wakes without a jump", () => {
  const parts = ["Hips", "Head", "HandL", "HandR", "FootL", "FootR"];
  const pose = () => parts.map(name => position(name));
  play("sleep_enter")(1);
  const end = pose();
  const sample = play("sleep");
  for (const t of [0, .25, .5, .75, 1]) {
    sample(t);
    if (!t) pose().forEach((p, i) => assert.ok(p.distanceTo(end[i]) < .001, parts[i]));
    assert.ok(position("Hips").y < .21);
    assert.ok(position("FootR").y > .25 && position("FootL").y > .25);
    assert.ok(position("Head").x > position("FootR").x + .9);
    assert.ok(position("ElbowL").y < .08);
    const cheek = node("Head").matrixWorld.clone().invert();
    const palm = node("HandL").children.find(child => child.morphTargetDictionary);
    const v = new Vector3();
    let gap = Infinity;
    for (let i = 0; i < palm.geometry.attributes.position.count; ++i) {
      palm.getVertexPosition(i, v).applyMatrix4(palm.matrixWorld).applyMatrix4(cheek);
      // Lower cheek in head-local space, just above the jaw.
      gap = Math.min(gap, Math.hypot(v.x - .155, v.y - .045, v.z + .10));
    }
    assert.ok(gap < .036, "hand to cheek " + gap);
  }
  play("wake")(0);
  pose().forEach((p, i) => assert.ok(p.distanceTo(end[i]) < .001, parts[i]));
});

test("tantrum goes from pout through alternating stamps to a flop and recovery", () => {
  const sample = play("tantrum");
  const duration = animations.find(c => c.name === "tantrum").duration;
  sample(.48 / duration);
  assert.ok(morph("Smile", "Pout") > .9);
  for (const [sec, side] of [[1.29, "L"], [1.61, "R"]]) {
    sample(sec / duration);
    assert.ok(morph("Hand" + side, "Fist") > .9);
    assert.ok(morph("Smile", "Shout") > .65);
    assert.ok(position("Foot" + side).y > .23);
  }
  sample(6.65 / duration);
  assert.ok(position("Head").y < .24);
  sample(1);
  assert.ok(position("Head").y > 1.25 && morph("Smile", "Pout") === 0);
});

test("the flower sprouts inside a finger and stays attached during the offer", () => {
  const sample = play("gift");
  sample(.5);
  const base = node("Gift").getWorldPosition(new Vector3());
  const point = new Vector3();
  let distance = Infinity;
  const hand = node("HandR");
  for (const child of hand.children) {
    if (child === node("Gift")) continue;
    child.traverse(mesh => {
      const points = mesh.geometry?.attributes.position;
      if (!points) return;
      for (let i = 0; i < points.count; ++i) {
        point.fromBufferAttribute(points, i).applyMatrix4(mesh.matrixWorld);
        distance = Math.min(distance, point.distanceTo(base));
      }
    });
  }
  assert.equal(node("Gift").parent, hand);
  assert.ok(distance < .018);
});
