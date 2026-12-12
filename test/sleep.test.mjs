import test from "node:test";
import assert from "node:assert/strict";
import { readFileSync } from "node:fs";
import spiders from "../models/spider-man/manifest.json" with { type: "json" };
import { AnimationMixer, Box3, Vector3, Texture } from "three";
import { GLTFLoader } from "three/addons/loaders/GLTFLoader.js";

async function rig(id) {
  const folder = ["big-hero", "small-hero", "eve", "bb-8"].includes(id) ? id : "spider-man";
  const data = readFileSync(new URL(`../models/${folder}/${id}.glb`, import.meta.url));
  const loader = new GLTFLoader().register(() => ({ name: "TestTexture", loadTexture: async () => new Texture() }));
  const { animations, scene } = await loader.parseAsync(
    data.buffer.slice(data.byteOffset, data.byteOffset + data.length), "");
  const mixer = new AnimationMixer(scene);
  const node = name => scene.getObjectByName(name);
  function play(name) {
    mixer.stopAllAction();
    const motion = animations.find(c => c.name === name);
    assert.ok(motion, id + " " + name);
    mixer.clipAction(motion).play();
    return t => {
      mixer.setTime(t * motion.duration);
      scene.updateMatrixWorld(true);
    };
  }
  return {
    play, node, pos: name => node(name).getWorldPosition(new Vector3()),
    bounds: name => new Box3().setFromObject(name ? node(name) : scene, true),
  };
}

test("Big Hero inclines his head and holds the waving hand close, elbow down", async () => {
  const { play, pos, bounds } = await rig("big-hero");
  const at = play("wave");
  const tips = [];
  for (const t of [.36, .47, .58, .69]) {
    at(t);
    const hand = bounds("PalmR"), elbow = bounds("ArmR"), head = pos("Head");
    assert.ok(elbow.min.y < 1.03 && hand.max.y > 1.45, "low elbow, fingers upright");
    assert.ok(head.x < -.16 && head.x - pos("WristR").x < .55, "head leans toward the hand");
    assert.ok(hand.max.y < head.y + .04 && hand.min.x > -.96, "wave silhouette");
    tips.push(hand.getCenter(new Vector3()).x);
  }
  assert.ok(Math.max(...tips) - Math.min(...tips) > .03);
});

test("Big Hero sleeps on his belly with both legs behind him", async () => {
  const { play, pos, node, bounds } = await rig("big-hero");
  const at = play("sleep");
  for (const t of [0,.25,.5,.75,.999]) {
    at(t);
    const chest = new Vector3(0,0,1).transformDirection(node("Body").matrixWorld);
    assert.ok(chest.y < -.95, "chest faces the ground");
    assert.ok(pos("Head").y < .48 && bounds().max.y < 1.1);
    for (const side of ["L","R"]) assert.ok(pos("Hip"+side).x - pos("Head").x > .96);
  }
});

test("Both heroes keep contact with the floor or case throughout sleep and wake", async () => {
  for (const id of ["big-hero", "small-hero"]) {
    const { play, bounds, node } = await rig(id);
    for (const clip of ["sleep_enter", "sleep", "wake"]) {
      const at = play(clip);
      for (let i = 0; i < 40; ++i) {
        at(i/40);
        const floor = node("ChargingDock") ? .15 * node("ChargingDock").scale.x : 0;
        assert.ok(Math.abs(bounds("FootL").min.y - floor) < .002, id + " " + clip);
        assert.ok(Math.abs(bounds("FootR").min.y - floor) < .002, id + " " + clip);
        for (const side of ["L", "R"]) {
          const hand = bounds("Palm" + side);
          assert.ok(hand.min.y >= -.005 && hand.min.x > -1.08 && hand.max.x < 1.08);
        }
      }
    }
  }
});

test("Small Hero settles into a charging case and puts it away again", async () => {
  const { play, node, bounds } = await rig("small-hero");
  play("sleep")(.3);
  assert.ok(node("Body").scale.y < .9);
  assert.ok(bounds("ChargingDock").max.x > .6);
  assert.ok(Math.abs(bounds("ChargingDock").min.y) < .001);
  play("wake")(.999);
  assert.ok(node("ChargingDock").scale.x < .01);
});

test("EVE folds into standby and BB-8 parks the dome and retracts the aerials", async () => {
  const eve = await rig("eve");
  const ball = await rig("bb-8");
  ball.play("idle")(0);
  const antenna = ball.node("Aerials").position.clone();
  eve.play("sleep")(.5);
  ball.play("sleep")(.5);
  assert.ok(eve.node("PlantLight").scale.x >= .8);
  assert.ok(eve.pos("ShoulderL").x < .32);
  assert.ok(ball.node("Aerials").position.distanceTo(antenna) > .21);
  assert.ok(ball.node("OpticLight").scale.x < .01);
  const domeAxis = new Vector3(0, 1, 0).transformDirection(ball.node("Mount").matrixWorld);
  assert.ok(domeAxis.x < -.65, "dome rolled down the left side of the sphere");
  eve.play("wake")(.999);
  ball.play("wake")(.999);
  assert.ok(eve.node("PlantLight").scale.x < .02);
  assert.ok(eve.pos("ShoulderL").x > .43);
  assert.ok(ball.node("Aerials").position.distanceTo(antenna) < .01);
  assert.ok(ball.node("OpticLight").scale.x > .99);
});

test("Spider-Man suits recline in distinct poses on a web and return to standing", async () => {
  assert.equal(spiders.animations.sleep_enter.next, "sleep");
  assert.equal(spiders.animations.sleep.loop, true);
  assert.equal(spiders.animations.wake.loop, false);
  const positions = new Set();
  for (const { id } of spiders.models) {
    const { play, node, pos } = await rig(id);
    play("sleep_enter")(.999);
    const landing = pos("Head");
    const at = play("sleep");
    at(0);
    assert.ok(pos("Head").distanceTo(landing) < .005, id);
    assert.ok(node("Hammock").scale.x > 120, id);
    assert.ok(node("Eyelids").scale.x > node("Lenses").scale.x, id + " closes eyes");
    assert.ok(pos("Head").x - pos("FootL").x > .84 && pos("Head").y < 1);
    positions.add(["HandR", "FootL", "FootR"].map(n => pos(n).x.toFixed(2)).join());
    at(.5);
    assert.ok(pos("Head").distanceTo(landing) > .002);
    const wake = play("wake");
    wake(0);
    assert.ok(pos("Head").distanceTo(landing) < .005);
    wake(.999);
    assert.ok(node("Hammock").scale.x < 1.1 && pos("Head").y > 1.38);
    assert.ok(node("Eyelids").scale.x < node("Lenses").scale.x, id + " opens eyes");
  }
  assert.equal(positions.size, spiders.models.length);
});

test("Tiny suits advance their feet, bend the glove joints and wave beside the mask", async () => {
  for (const { id } of spiders.models) {
    const { play, pos } = await rig(id);
    const stride = play("walking");
    for (const [foot, start] of [["FootR", 0], ["FootL", .5]]) {
      stride(start + .125);
      const behind = pos(foot);
      stride(start + .375);
      const forward = pos(foot);
      assert.ok(forward.z > behind.z + .17 && forward.y > .13, id + " " + foot);
    }
    const sit = play("sitting");
    sit(.125);
    const ankle = pos("FootL");
    assert.ok(pos("Pelvis").y-ankle.y > .17 && ankle.z > .14, id+" legs hang below seat");
    sit(.375);
    assert.ok(ankle.distanceTo(pos("FootL")) > .07, id+" swinging shin");
    const turn = play("hang_enter");
    for (let i=0; i<24; i++) {
      turn(i/24);
      const head = pos("Head");
      assert.ok(Math.abs(head.x)<.61 && head.y>.39 && head.y<1.56, id+" inversion");
    }
    turn(.999);
    const upsideDown = pos("Head");
    const hang = play("hanging");
    hang(0);
    assert.ok(upsideDown.distanceTo(pos("Head"))<.005);
    hang(.5);
    assert.ok(pos("Head").y < pos("Pelvis").y && pos("FootL").y > 1.55);
    play("swinging")(.48);
    assert.ok(pos("HandR").y > pos("Spine").y + .4 && pos("HandR").x > .39);
    const curl = pos("FingersTipR").sub(pos("FingersR"));
    const wave = play("wave");
    wave(.48);
    assert.ok(curl.distanceTo(pos("FingersTipR").sub(pos("FingersR"))) > .022);
    assert.ok(pos("HandR").x > .44 && pos("FingersR").y > pos("HandR").y + .06);
  }
});

test("Spider suits lower onto the ledge and push up without snapping", async () => {
  for (const {id} of spiders.models) {
    const {play,pos} = await rig(id);
    const joints = () => ["Head","HandL","HandR","FootL","FootR","Pelvis"].map(pos);
    const gap = (a,b) => Math.max(...a.map((v,i)=>v.distanceTo(b[i])));
    play("idle")(0);
    const start = joints();
    const sit = play("sit_down");
    sit(0);
    assert.ok(gap(joints(),start)<.005, id);
    sit(.5);
    assert.ok(pos("Pelvis").y < start[5].y-.05);
    sit(.999);
    const seated = joints();
    play("sitting")(0);
    assert.ok(gap(joints(),seated)<.005, id);
    const lift = play("stand_up");
    lift(0);
    assert.ok(gap(joints(),seated)<.005, id);
    lift(.999);
    assert.ok(gap(joints(),start)<.005, id);
  }
});
