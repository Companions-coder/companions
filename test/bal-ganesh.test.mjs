import assert from "node:assert/strict";
import { readFileSync } from "node:fs";
import test from "node:test";
import { AnimationMixer, Box3, LoopOnce, Raycaster, Vector3 } from "three";
import { GLTFLoader } from "three/addons/loaders/GLTFLoader.js";
import { characters } from "../app/characters.mjs";
import { postureClip } from "../app/companion-motion.mjs";

const entry = characters.get("bal-ganesh");
const glb = readFileSync(new URL("../models/bal-ganesh/" + entry.file, import.meta.url));
const { scene, animations } = await new GLTFLoader().parseAsync(
  glb.buffer.slice(glb.byteOffset, glb.byteOffset + glb.length), "");

test("Bal Ganesh ships one self-contained 3D clip for each movement and menu action", () => {
  const data = JSON.parse(glb.subarray(20, 20 + glb.readUInt32LE(12)));
  assert.equal(entry.name, "Bal Ganesh");
  assert.equal(animations.some(clip => /salute/i.test(clip.name)), false);
  assert.equal(Object.values(entry.animations).some(clip => /salute/i.test(clip.label)), false);
  assert.ok(data.buffers.every(buffer => !buffer.uri));
  assert.deepEqual(animations.map(c => c.name).sort(), Object.keys(entry.animations).sort());
  assert.equal(entry.animations[entry.animations.sleep_enter.next].loop, true);
  for (const clip of animations) {
    assert.ok(clip.duration > 0 && clip.validate(), clip.name);
    for (const track of clip.tracks) {
      assert.ok(scene.getObjectByName(track.name.split(".")[0]), track.name);
      if (!entry.animations[clip.name].loop) continue;
      const width = track.getValueSize();
      for (let i = 0; i < width; i++) {
        assert.ok(Math.abs(track.values[i] - track.values[track.values.length - width + i]) < 1e-5,
          clip.name + " discontinuity in " + track.name);
      }
    }
  }
});

test("leaving the seat stands first even while hovering and releases the final pose", () => {
  const settings = entry.animations;
  for (const next of ["idle", "walking", "bow", "dance"]) {
    assert.equal(postureClip(settings, "sitting", next), "stand_up");
  }
  assert.equal(postureClip(settings, "sleep", "wake"), "wake");
  assert.equal(postureClip(settings, "bow", "sitting"), "sit_down");
  assert.equal(postureClip(settings, "sit_down", "sleep_enter", true), null);
  assert.equal(postureClip(settings, "stand_up", "sitting", true), "sit_down");
  const mixer = new AnimationMixer(scene);
  const clip = animations.find(a => a.name === "stand_up");
  const action = mixer.clipAction(clip).setLoop(LoopOnce, 1).play();
  action.clampWhenFinished = true;
  mixer.update(.45);
  assert.equal(postureClip(settings, "stand_up", "idle", action.isRunning()), null);
  mixer.update(clip.duration);
  assert.equal(postureClip(settings, "stand_up", "idle", action.isRunning()), "idle");
  mixer.stopAllAction();
});

test("walking articulates both knees and elbows without stretching the legs", () => {
  const walk = animations.find(clip => clip.name === "walking");
  assert.ok(!walk.tracks.some(track => track.name.endsWith(".scale")));
  for (const joint of ["KneeL", "KneeR", "ElbowL", "ElbowR"]) {
    const track = walk.tracks.find(item => item.name === joint + ".quaternion");
    assert.ok(track && track.times.length > 5, joint);
  }
});

test("Bal Ganesh plants each foot on the backward stroke and lifts it going forward", () => {
  const mixer = new AnimationMixer(scene);
  const clip = animations.find(c => c.name === "walking");
  mixer.clipAction(clip).play();
  for (const side of ["R", "L"]) {
    const foot = scene.getObjectByName("Foot" + side);
    const sample = t => {
      mixer.setTime(((t + (side === "L" ? .5 : 0)) % 1) * clip.duration / 4);
      return foot.getWorldPosition(new Vector3());
    };
    assert.ok(sample(.75).y - sample(.25).y > .08);
    assert.ok(sample(.875).z - sample(.625).z > .24);
    assert.ok(sample(.125).z - sample(.375).z > .18);
  }
  mixer.stopAllAction();
});

test("guard speed matches the planted shoe in both directions through all four strides", () => {
  const mixer = new AnimationMixer(scene);
  const walk = animations.find(clip => clip.name === "walking");
  const pace = entry.walkSpeed;
  const stride = walk.duration / 4;
  mixer.clipAction(walk).play();
  for (const dir of [-1, 1]) {
    for (const [index, side] of ["R", "L"].entries()) {
      const foot = scene.getObjectByName("Foot" + side);
      const arm = scene.getObjectByName("Wrist" + side);
      for (let cycle = 0; cycle < 4; cycle++) {
        const samples = [], swing = [];
        for (let i = 0; i <= 24; i++) {
          const t = stride * (cycle + .5 * index + i / 48);
          mixer.setTime(t);
          const { x, z } = foot.getWorldPosition(new Vector3());
          const heading = dir * entry.walkAngle;
          samples.push((x * Math.cos(heading) + z * Math.sin(heading)) * 172 / 2.2 + t * pace * dir);
          swing.push(arm.getWorldPosition(new Vector3()).z);
        }
        assert.ok(Math.max(...samples) - Math.min(...samples) < .25, side + " slides");
        assert.ok(swing.at(-1) > swing[0] + .04, side + " arm is moving with the foot");
      }
    }
  }
  mixer.stopAllAction();
});

test("the pose transitions fold the knees and sleep keeps both eyelids closed", () => {
  const mixer = new AnimationMixer(scene);
  const height = (name, t) => {
    mixer.stopAllAction();
    const clip = animations.find(c => c.name === name);
    mixer.clipAction(clip).play();
    mixer.setTime(clip.duration * t);
    return scene.getObjectByName("Waist").getWorldPosition(new Vector3()).y;
  };
  const upright = height("idle", 0), seated = height("sitting", 0);
  assert.ok(upright > seated + .35);
  for (const [name, from, to] of [["sit_down", upright, seated], ["stand_up", seated, upright]]) {
    assert.ok(Math.abs(height(name, 0) - from) < .01);
    assert.ok(Math.abs(height(name, .5) - (from + to) / 2) < .02);
    assert.ok(Math.abs(height(name, .999) - to) < .01);
  }
  assert.ok(Math.abs(height("sleep", .53) - seated) < .01);
  const eyes = scene.getObjectsByProperty("isMesh", true).filter(obj => obj.name.includes("Blink"));
  assert.ok(eyes.length >= 2 && eyes.every(mesh => mesh.morphTargetInfluences[0] > .99));
  mixer.stopAllAction();
});

test("the reduced face has no triangles folded back through the skin", () => {
  const surface = scene.getObjectByName("Head").children.find(
    mesh => mesh.name.includes("Sway") && mesh.material.name.startsWith("Apricot"));
  const { index, attributes: { position, normal } } = surface.geometry;
  const a = new Vector3(), b = new Vector3(), c = new Vector3(), axis = new Vector3();
  for (let i = 0; i < index.count; i += 3) {
    a.fromBufferAttribute(position, index.getX(i));
    b.fromBufferAttribute(position, index.getX(i + 1)).sub(a);
    c.fromBufferAttribute(position, index.getX(i + 2)).sub(a);
    axis.fromBufferAttribute(normal, index.getX(i));
    assert.ok(b.cross(c).dot(axis) > 0, "face triangle " + i / 3);
  }
});

test("the haar sits on both shoulders and its pendant stays over the chest", () => {
  const mixer = new AnimationMixer(scene);
  const pendant = scene.getObjectByName("HaarPendant");
  const chain = scene.getObjectByName("Haar");
  const belly = scene.getObjectByName("Belly");
  const waist = scene.getObjectByName("Waist");
  for (const piece of [chain, pendant]) {
    assert.ok(piece?.isSkinnedMesh);
    assert.deepEqual(piece.skeleton.bones.map(b => b.name), belly.skeleton.bones.map(b => b.name));
  }
  for (const name of ["idle", "walking", "sitting", "sleep", "bow", "dance"]) {
    const clip = animations.find(c => c.name === name);
    const action = mixer.clipAction(clip).play();
    for (let i = 0; i < 8; i++) {
      mixer.setTime(i * clip.duration / 8);
      scene.updateMatrixWorld(true);
      const p = new Box3().setFromObject(pendant, true).getCenter(new Vector3());
      const mid = waist.getWorldPosition(new Vector3()).x;
      assert.ok(Math.abs(p.x - mid) < .045, name + " pendant drifts to the side");
      const ray = new Raycaster(p.clone().add(new Vector3(0, 0, .4)), new Vector3(0, 0, -1));
      const hit = ray.intersectObject(belly)[0];
      assert.ok(hit && p.z - hit.point.z > .012 && p.z - hit.point.z < .036, name + " pendant depth");
      if (i === 0) {
        const drape = new Box3().setFromObject(chain, true);
        assert.ok(drape.min.x < mid - .1 && drape.max.x > mid + .1);
      }
    }
    action.stop();
  }
});

test("the crown, toes and staff fit inside the 2.2-unit frame throughout the turn", () => {
  const mixer = new AnimationMixer(scene);
  const bounds = new Box3();
  const corner = new Vector3();
  const point = new Vector3();
  const foot = scene.getObjectByName("FootL");
  const other = scene.getObjectByName("FootR");
  for (const clip of animations) {
    const action = mixer.clipAction(clip).play();
    const steps = Math.ceil(clip.duration * 50);
    for (let i = 0; i < steps; i++) {
      mixer.setTime(i / steps * clip.duration);
      scene.updateMatrixWorld(true);
      bounds.setFromObject(foot, true).expandByObject(other, true);
      const floor = bounds.min.y;
      scene.traverse(mesh => {
        if (!mesh.isMesh) return;
        if (!mesh.geometry.boundingBox) mesh.geometry.computeBoundingBox();
        const box = mesh.geometry.boundingBox;
        for (let j = 0; j < 8; j++) {
          corner.set(j & 1 ? box.max.x : box.min.x, j & 2 ? box.max.y : box.min.y, j & 4 ? box.max.z : box.min.z);
          point.copy(corner).applyMatrix4(mesh.matrixWorld);
          if (point.y - floor > 2.15 || Math.hypot(point.x, point.z) > 1.095) {
            // A long diagonal prop's box can overestimate the actual silhouette.
            for (let k = 0; k < mesh.geometry.attributes.position.count; k++) {
              mesh.getVertexPosition(k, point).applyMatrix4(mesh.matrixWorld);
              if (point.y - floor > 2.15 || Math.hypot(point.x, point.z) > 1.095) {
                assert.fail([clip.name, i, mesh.name, point.toArray()].join(" "));
              }
            }
            break;
          }
        }
      });
    }
    action.stop();
  }
});
