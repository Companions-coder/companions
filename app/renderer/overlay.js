import * as THREE from "three";
import { GLTFLoader } from "three/addons/loaders/GLTFLoader.js";
import { gsap } from "gsap";
import { characters } from "../characters.mjs";
import { postureClip } from "../companion-motion.mjs";
import { contactShadows, studioMap } from "./ganesh-studio.js";
import { silkLayer } from "./spider-silk.js";

const canvas = document.querySelector("#view");
const drawSilk = silkLayer(document.querySelector("#silk"));
const fallback = document.querySelector("#fallback");
const cue = document.querySelector("#cue");
const connectionStatus = document.querySelector("#connection");
const scene = new THREE.Scene();
const stage = new THREE.Group();
scene.add(stage);
const castWeb = new THREE.Line(
  new THREE.BufferGeometry().setAttribute("position", new THREE.BufferAttribute(new Float32Array(6), 3)),
  new THREE.LineBasicMaterial({ color: "#e9f6ff", transparent: true, opacity: .82 }),
);
castWeb.visible = false;
castWeb.frustumCulled = false;
scene.add(castWeb);
const wristPosition = new THREE.Vector3();
const contact = new THREE.Vector3();
const feet = [];
const soles = [];
const projection = new THREE.Matrix4();
const laptopPhases = new Set(["typing", "working", "checking"]);
const camera = new THREE.OrthographicCamera();
const target = new THREE.Vector3(0, .94, 0);
const desktopView = { x: 2.25, y: 2.05, z: 7, targetY: .94, zoom: 1 };
const eveView = { x: .85, y: 1.63, z: 7, targetY: 1.08, zoom: .95 };
const walleView = { x: 0, y: 1.94, z: 7, targetY: 1.02, zoom: .94 };
const ganeshView = { x: 0, y: 1.095, z: 7, targetY: 1.01, zoom: 1 };
const characterView = { x: 0, y: 1.32, z: 7, targetY: 1, zoom: 1 };
const deskView = { x: 4.3, y: 3.05, z: 6.0, targetY: .745, zoom: 1.23 };
const framing = { ...desktopView };
let framingDesk = false;
camera.near = .1;
camera.far = 50;
pointCamera();
const fillLight = new THREE.HemisphereLight("#eff4fb", "#5e3d45", 2.45);
scene.add(fillLight);
const keyLight = new THREE.DirectionalLight("#fff1e6", 2.4);
const rimLight = new THREE.DirectionalLight("#6b93ff", 2.2);
keyLight.position.set(-3, 4, 5);
rimLight.position.set(2, 3, -4);
scene.add(keyLight, rimLight);
scene.add(keyLight.target);
Object.assign(keyLight.shadow.camera, { left: -1.24, right: 1.24, top: 1.24, bottom: -1.24, near: 4, far: 12 });
keyLight.shadow.camera.updateProjectionMatrix();
keyLight.shadow.mapSize.set(512, 512);
keyLight.shadow.radius = 5;
keyLight.shadow.normalBias = .008;
keyLight.shadow.bias = -.0004;
keyLight.shadow.intensity = .60;
const contactPatches = contactShadows(scene);

const loader = new GLTFLoader();
const manifest = fetch("/manifest.json").then(response => response.json());
let renderer;
let desired;
let model;
let wrist;
let leftWrist;
let hammock;
let pelvis;
let mixer;
let drive;
let treads;
let studio;
let looking;
const animatedHead = new THREE.Quaternion();
const rollOrientation = new THREE.Quaternion();
const rollAxis = new THREE.Vector3();
const rollStep = new THREE.Quaternion();
let current;
let clips;
let animationSettings;
let strideSpeed = 86;
let assetRequest = 0;
let loadingId;
let travel;
let followMotion;
let lastWork;
let stageY = 0;
let supportOffset = 0;
let pointer = null;
let hovered = false;
let pressed = false;
let testedSample;
const pixel = new Uint8Array(4);
try {
  renderer = new THREE.WebGLRenderer({ canvas, alpha: true, antialias: true, powerPreference: "low-power" });
  renderer.setClearColor(0, 0);
  renderer.setPixelRatio(Math.min(devicePixelRatio, 1.8));
  renderer.toneMapping = THREE.ACESFilmicToneMapping;
  renderer.toneMappingExposure = 1.05;
} catch {
  fallback.hidden = false;
}

function resize() {
  if (!renderer) return;
  const w = desired?.flight?.size ?? innerWidth;
  const h = desired?.flight?.size ?? innerHeight;
  const height = 2.20;
  camera.left = -height * w / h / 2;
  camera.right = -camera.left;
  camera.top = height / 2;
  camera.bottom = -camera.top;
  camera.updateProjectionMatrix();
  renderer.setSize(w, h, false);
}
resize();
addEventListener("resize", resize);

function pointCamera() {
  camera.position.set(framing.x, framing.y, framing.z);
  target.y = framing.targetY;
  camera.lookAt(target);
  camera.zoom = framing.zoom;
  camera.updateProjectionMatrix();
  camera.updateMatrixWorld();
}

function frameDesk(enabled) {
  if (enabled === framingDesk) return;
  framingDesk = enabled;
  gsap.to(framing, { ...(enabled ? deskView : desktopView),
    duration: .28, ease: "power2.out", overwrite: true, onUpdate: pointCamera });
}

function dispose(root) {
  root.traverse(object => {
    if (!object.isMesh) return;
    object.geometry.dispose();
    for (const material of Array.isArray(object.material) ? object.material : [object.material]) {
      for (const value of Object.values(material)) if (value?.isTexture) value.dispose();
      material.dispose();
    }
  });
}

function destroyModel() {
  if (!model) return;
  mixer.stopAllAction();
  mixer.uncacheRoot(model);
  mixer = null;
  drive = null;
  treads = null;
  looking = null;
  stage.remove(model);
  dispose(model);
  model = null;
  wrist = leftWrist = hammock = null;
  pelvis = null;
  feet.length = 0;
  soles.length = 0;
  current = null;
}

function play(phase, duration, restart = false, arrived = false) {
  if (current && !arrived && phase !== "walking") {
    phase = postureClip(animationSettings, current.getClip().name, phase, current.isRunning());
    if (phase === null) return;
  }
  canvas.dataset.animation = phase;
  if (!mixer) return;
  const clip = clips.get(phase) || clips.get("idle");
  if (!clip) return;
  const previous = current;
  // Compacting the suspension animates the same rigid links as driving.
  // Start from the indexed rest pose before the fold mixer captures them.
  if (treads && phase === "sleep_enter" && previous?.getClip().name !== phase) treads.setTime(0);
  const next = mixer.clipAction(clip);
  if (previous === next && !restart) return;
  const loop = animationSettings[phase]?.loop ?? true;
  next.reset().setLoop(loop ? THREE.LoopRepeat : THREE.LoopOnce, loop ? Infinity : 1);
  next.clampWhenFinished = !loop;
  next.setEffectiveTimeScale(!loop && duration ? clip.duration * 1000 / duration : 1);
  next.setEffectiveWeight(1).play();
  if (previous && previous !== next) {
    const transition = animationSettings[phase]?.transition || animationSettings[previous.getClip().name]?.transition;
    const fade = desired.category === "bal-ganesh" ? (transition ? .16 : .34) : .19;
    previous.crossFadeTo(next, fade, false);
  }
  current = next;
}

function present(restart = false) {
  if (!desired) return;
  const { anchor, phase } = desired;
  if (desired.desktop) {
    // A web launch takes over from the current pose. Do not finish a
    // seated transition in midair while the host has already started moving.
    play(phase, desired.flight?.duration, restart, !!desired.flight);
    if (phase === "walking") {
      current?.setEffectiveTimeScale(Math.max(.3, desired.speed / (strideSpeed * desired.scale * framing.zoom)));
    }
    return;
  }
  frameDesk(phase !== "idle");
  if (travel && phase === "idle") {
    stageY = 0;
    stage.position.set(0, supportOffset, 0);
    play(travel.animation, travel.duration);
    return;
  }
  let animation = phase;
  if (phase === "idle") {
    if (desired.greet) animation = "needs_input";
    else if (followMotion?.pace) animation = "walking";
    else if (anchor === "ceiling") animation = "hanging";
    else if (anchor === "window") animation = "perched";
    else animation = anchor === "roaming" ? "idle" : "lounging";
  } else if (phase === "stopped" || phase === "disconnected") {
    animation = laptopPhases.has(lastWork) ? "stopped_laptop" : "stopped";
  } else if (phase === "redirected" && !laptopPhases.has(lastWork)) {
    animation = "redirected_free";
  } else if (phase === "finished" && !laptopPhases.has(lastWork)) {
    animation = "settled";
  }
  stageY = animation === "lounging" ? .15 : anchor === "ceiling" && animation !== "hanging" ? -.04 : 0;
  stage.position.set(animation === "lounging" ? -.06 : 0, stageY + supportOffset, 0);
  play(animation);
  if (animation === "walking" && followMotion) current?.setEffectiveTimeScale(.48 + followMotion.pace * .95);
}

async function loadModel(id, category = "spider-man") {
  if (!renderer) return;
  const request = ++assetRequest;
  loadingId = id;
  try {
    const character = characters.get(category);
    const catalog = character ?? await manifest;
    const entry = character ?? catalog.models.find(item => item.id === id);
    if (!entry) throw new Error("Model is unavailable.");
    const asset = await loader.loadAsync(`/${character ? category : "models"}/${entry.file}`);
    if (request !== assetRequest) {
      dispose(asset.scene);
      return;
    }
    destroyModel();
    model = asset.scene;
    const portrait = category === "bal-ganesh" || category === "baby-groot";
    if (portrait || category === "wall-e") {
      looking = model.getObjectByName("Head");
      animatedHead.copy(looking.quaternion);
    }
    model.traverse(node => {
      if ((portrait || !character) && node.isMesh) {
        node.castShadow = node.receiveShadow = true;
        if (node.isSkinnedMesh) node.frustumCulled = false;
      }
      if (character && ["FootL", "FootR", "ChargingDock"].includes(node.name)) {
        node.traverse(part => { if (part.isMesh) soles.push(part); });
      }
      if (!node.isBone || character) return;
      const name = node.name.replaceAll(".", "");
      if (name === "HandR") wrist = node;
      else if (name === "HandL") leftWrist = node;
      else if (name === "Hammock") hammock = node;
      else if (name === "Pelvis") pelvis = node;
      else if (name === "FootL" || name === "FootR") feet.push(node);
    });
    model.updateMatrixWorld(true);
    stage.add(model);
    clips = new Map(asset.animations.map(clip => [clip.name, clip]));
    if (category === "bb-8") {
      // Keep the GLB's standalone walk cycle. In the overlay, wheel rotation
      // follows travel distance and survives a change of heading or animation.
      const walk = clips.get("walking");
      walk.tracks = walk.tracks.filter(track => track.name !== "Roll.quaternion");
      drive = model.getObjectByName("Roll").children[0];
      rollOrientation.identity();
    }
    if (category === "wall-e") {
      // A cross-fade between belt positions would pull shoes through the wheels.
      // Pause a separate drive cycle instead, keeping the last link positions.
      const walk = clips.get("walking");
      const onBelt = track => /^(Link|Roller)[LR]\d+\./.test(track.name);
      const belt = new THREE.AnimationClip("belt", walk.duration, walk.tracks.filter(onBelt));
      walk.tracks = walk.tracks.filter(track => !onBelt(track));
      treads = new THREE.AnimationMixer(model);
      treads.clipAction(belt).play();
    }
    animationSettings = catalog.animations;
    strideSpeed = catalog.walkSpeed ?? 86;
    mixer = new THREE.AnimationMixer(model);
    mixer.addEventListener("finished", ({ action }) => {
      if (action === current && animationSettings[action.getClip().name]?.transition &&
          desired.phase !== action.getClip().name) {
        // The user may have changed actions while the knees were folding.
        queueMicrotask(() => {
          if (action === current) play(desired.phase, undefined, false, true);
        });
        return;
      }
      if (desired?.desktop && desired.actionId !== null && desired.category === category && action === current) {
        window.actor.actionDone(desired.actionId);
      }
    });
    fallback.hidden = true;
    canvas.dataset.model = id;
    if (desired?.desktop) window.actor.ready(category, id);
    present();
  } catch (error) {
    console.error("Could not load companion model", error);
    if (request === assetRequest) fallback.hidden = false;
  }
}

window.actor.onState(state => {
  const previous = desired;
  if (desired?.key !== state.key || state.phase === "idle") lastWork = null;
  if (state.phase === "working") {
    lastWork ||= state.phase;
  } else if (laptopPhases.has(state.phase) || state.phase === "browsing" || state.phase === "researching") {
    lastWork = state.phase;
  }
  desired = state;
  if (state.desktop) {
    if (state.flight || previous?.flight) {
      const size = state.flight ? state.flight.size + "px" : "";
      canvas.style.width = canvas.style.height = size;
      canvas.style.left = state.flight ? state.flight.x + "px" : "";
      canvas.style.top = state.flight ? state.flight.y + "px" : "";
      if (previous?.flight?.size !== state.flight?.size) resize();
    }
    canvas.style.transform = state.corner === "right" || state.flight?.direction < 0 ? "scaleX(-1)" : "";
    canvas.dataset.phase = state.phase;
    canvas.setAttribute("aria-label", state.label);
    if (previous?.category !== state.category || previous?.model !== state.model) {
      pressed = false;
      setHovered(false);
      pointer = null;
      supportOffset = 0;
      stage.position.set(0, 0, 0);
      stage.rotation.set(0, 0, 0);
      const character = characters.has(state.category);
      const ganesh = state.category === "bal-ganesh";
      const groot = state.category === "baby-groot";
      const portrait = ganesh || groot;
      const compactor = state.category === "wall-e";
      Object.assign(framing, ganesh ? ganeshView : compactor ? walleView
        : state.category === "eve" ? eveView : character ? characterView : desktopView);
      // Reserve space above the crown when the window straddles a ledge.
      if (!character) framing.zoom = .952;
      if (groot) framing.zoom = .965;
      fillLight.groundColor.set(portrait ? "#c78c6b" : character ? "#667889" : "#5e3d45");
      keyLight.color.set(portrait ? "#fff4e8" : character ? "#f1f7ff" : "#fff1e6");
      rimLight.color.set(portrait ? "#ffe6b7" : "#6b93ff");
      scene.environment = portrait || compactor || !character ? (studio ??= studioMap()) : null;
      scene.environmentIntensity = !character ? .31 : compactor ? .38 : .58;
      fillLight.intensity = !character ? 1.95 : groot ? 1.25 : ganesh ? .90 : 2.45;
      keyLight.intensity = !character ? 2.88 : portrait ? 2.84 : 2.4;
      rimLight.intensity = !character ? 3.16 : portrait ? 3.35 : 2.2;
      keyLight.position.set(portrait ? -4.7 : -3, portrait ? 5.25 : 4, 5);
      keyLight.target.position.y = portrait || !character ? 1 : 0;
      keyLight.castShadow = portrait || !character;
      keyLight.shadow.intensity = character ? .60 : .53;
      keyLight.shadow.normalBias = character ? .008 : .011;
      if (renderer) {
        renderer.shadowMap.enabled = portrait || !character;
        renderer.shadowMap.type = THREE.PCFShadowMap;
        renderer.toneMappingExposure = ganesh ? .97 : 1.05;
        renderer.setPixelRatio(portrait || compactor || !character ? Math.min(2.5, devicePixelRatio * 1.8) : Math.min(devicePixelRatio, 1.8));
      }
      pointCamera();
      destroyModel();
      void loadModel(state.model, state.category);
    }
    present(previous?.actionId !== state.actionId);
    return;
  }
  if (!previous) document.title = "Spider Companion Character";
  canvas.dataset.phase = state.phase;
  canvas.setAttribute("aria-label", state.label);
  cue.title = `${state.label} needs your input`;
  cue.toggleAttribute("data-visible", state.waiting);
  connectionStatus.hidden = state.phase !== "disconnected";
  if (state.model !== loadingId) void loadModel(state.model);
  present();
});

window.actor.onTravel(({ duration, direction, swing }) => {
  travel?.timeline.kill();
  const animation = swing ? "swinging" : "walking";
  const seconds = duration / 1000;
  const timeline = gsap.timeline({
    onComplete: () => {
      travel = null;
      present();
    },
  });
  timeline.to(stage.rotation, { y: (swing ? .54 : 1.09) * direction, z: -.11 * direction,
    duration: seconds * .20, ease: "power2.out" }, 0)
    .to(stage.rotation, { y: 0, z: 0, duration: seconds * .28, ease: "sine.inOut" }, seconds * .72);
  travel = { timeline, animation, direction, duration };
  present();
});

window.actor.onFollow(motion => {
  if (travel && motion) {
    travel.timeline.kill();
    travel = null;
    stage.rotation.set(0, 0, 0);
  }
  if (!motion) stage.rotation.y = 0;
  followMotion = motion;
  present();
});

function drawWeb() {
  castWeb.visible = Boolean(wrist && travel && canvas.dataset.animation === "swinging");
  if (!castWeb.visible) return;
  wrist.getWorldPosition(wristPosition);
  const vertices = castWeb.geometry.attributes.position;
  vertices.setXYZ(0, wristPosition.x, wristPosition.y, wristPosition.z);
  vertices.setXYZ(1, travel.direction * .47, 2.14, 0);
  vertices.needsUpdate = true;
}

function screenPoint(bone) {
  if (!bone) return null;
  bone.getWorldPosition(wristPosition).project(camera);
  return { x: (wristPosition.x+1)*.5, y: (1-wristPosition.y)*.5 };
}

function slingEnds() {
  if (!hammock || hammock.scale.x < 1) return null;
  // Endpoints of the center strand in the prop's unscaled rest space.
  // The bone grows from the middle during sleep_enter and recoils on wake.
  hammock.updateWorldMatrix(true, false);
  return [-1, 1].map(side => {
    contact.set(side*.892, .02, .281-.16).divideScalar(125);
    contact.applyMatrix4(hammock.matrixWorld).project(camera);
    return { x:(1+contact.x)*.5, y:(1-contact.y)*.5 };
  });
}

function lowestSole() {
  let bottom = Infinity;
  stage.updateMatrixWorld(true);
  for (const sole of soles) {
    projection.multiplyMatrices(camera.projectionMatrix, camera.matrixWorldInverse).multiply(sole.matrixWorld);
    const m = projection.elements;
    const points = sole.geometry.attributes.position;
    for (let i = 0; i < points.count; i++) {
      const y = m[1] * points.getX(i) + m[5] * points.getY(i) + m[9] * points.getZ(i) + m[13];
      bottom = Math.min(bottom, y);
    }
  }
  return bottom;
}

// Sole and toe cross sections in ankle space, from spider_suits.boot.
// Projecting each ellipse accounts for toe-off and turned feet.
const bootRings = [
  [-.055, -.096, .044, .070], [-.058, -.086, .091, .146],
  [-.060, -.068, .105, .168], [-.059, -.025, .107, .160],
];

function lowestBoot(foot) {
  foot.updateWorldMatrix(true, false);
  projection.multiplyMatrices(camera.projectionMatrix, camera.matrixWorldInverse).multiply(foot.matrixWorld);
  const m = projection.elements;
  let y = Infinity;
  for (const [center, height, rx, ry] of bootRings) {
    y = Math.min(y, m[5]*center + m[9]*height + m[13] - Math.hypot(m[1]*rx, m[5]*ry));
  }
  return y;
}

function alignWithWindow(delta) {
  // Keep the ground plane at its takeoff height while the tracks leave it.
  if (desired?.desktop && animationSettings?.[desired.phase]?.airborne && !animationSettings?.[current?.getClip().name]?.transition) {
    if (desired.category === "spider-man") {
      const end = desired.phase === "hanging" ? -.115 : 0;
      supportOffset = THREE.MathUtils.damp(supportOffset, end, 18, delta);
      stage.position.y = supportOffset;
    }
    return;
  }
  let nextOffset = 0;
  if (Number.isFinite(desired?.edge) && !travel) {
    let projectedY = Infinity;
    if (animationSettings?.[current?.getClip().name]?.floor) {
      // In the belly-down clips both feet lift clear of the ground. Blender
      // bakes the changing hand, elbow and torso contacts at local y = 0.
      stage.localToWorld(contact.set(0, 0, .40));
      projectedY = contact.project(camera).y;
    } else if (soles.length) {
      projectedY = lowestSole();
    } else if (drive) {
      stage.getWorldPosition(contact);
      projectedY = contact.project(camera).y;
    }
    const clip = current?.getClip();
    const transition = clip?.name === "sit_down" || clip?.name === "stand_up";
    if (desired.desktop && pelvis && (transition || clip?.name === "sitting")) {
      // Align the back of the thighs to the actual ledge, letting the boots
      // swing in front of the taskbar or foreground window.
      pelvis.getWorldPosition(contact);
      contact.y -= .085;
      contact.z += .085;
      projectedY = contact.project(camera).y;
      if (transition) {
        const progress = current.time / clip.duration;
        const seat = THREE.MathUtils.smoothstep(clip.name === "sit_down" ? progress : 1-progress, .08, .68);
        const sole = Math.min(...feet.map(lowestBoot));
        projectedY = THREE.MathUtils.lerp(sole, projectedY, seat);
      }
    } else if (desired.desktop || canvas.dataset.animation === "perched") {
      for (const foot of feet) {
        projectedY = Math.min(projectedY, lowestBoot(foot));
      }
    } else if (pelvis) {
      pelvis.getWorldPosition(contact);
      contact.y -= .10;
      contact.z -= .06;
      projectedY = contact.project(camera).y;
    }
    if (Number.isFinite(projectedY)) {
      const edgeY = 1 - 2 * desired.edge / innerHeight;
      const projectedUnits = camera.projectionMatrix.elements[5] * camera.matrixWorldInverse.elements[5];
      nextOffset = supportOffset + (edgeY - projectedY) / projectedUnits;
    }
  }
  const alignNow = soles.length || (feet.length && desired.desktop);
  supportOffset = alignNow && Number.isFinite(desired?.edge)
    ? nextOffset : THREE.MathUtils.damp(supportOffset, nextOffset, 24, delta);
  stage.position.y = stageY + supportOffset;
}

function setHovered(next, sample) {
  if (next === hovered && sample === undefined) return;
  hovered = next;
  canvas.style.cursor = pressed && desired?.desktop ? "grabbing" : hovered ? "pointer" : "default";
  window.actor.hover(hovered, sample);
}

function readHover() {
  if (desired?.desktop && testedSample === pointer.sample) return;
  testedSample = pointer.sample;
  const report = value => setHovered(pressed || value, pointer.sample);
  const gl = renderer.getContext();
  const px = desired?.corner === "right" ? innerWidth - 1 - pointer.x : pointer.x;
  const x = Math.floor(px * gl.drawingBufferWidth / innerWidth);
  const y = gl.drawingBufferHeight - 1 - Math.floor(pointer.y * gl.drawingBufferHeight / innerHeight);
  if (x < 0 || y < 0 || x >= gl.drawingBufferWidth || y >= gl.drawingBufferHeight) {
    report(false);
    return;
  }
  // Read the composited model alpha, including the current pose and props.
  gl.readPixels(x, y, 1, 1, gl.RGBA, gl.UNSIGNED_BYTE, pixel);
  report(pixel[3] > 92);
}

window.actor.onPointer(position => {
  pointer = position;
  if (!pointer) {
    // A queued hover exit can arrive after pointer capture on a fast drag.
    if (!desired?.desktop) pressed = false;
    setHovered(false);
  }
});
document.addEventListener("visibilitychange", () => {
  if (document.hidden) {
    releasePointer(true);
    pointer = null;
    setHovered(false);
  }
});
function releasePointer(cancelled) {
  if (!pressed) return;
  pressed = false;
  if (desired?.desktop) window.actor.release(cancelled);
}

canvas.addEventListener("pointerdown", event => {
  if (event.button !== 0 || !hovered || !event.isPrimary) return;
  pressed = true;
  if (desired?.desktop) {
    canvas.setPointerCapture(event.pointerId);
    canvas.style.cursor = "grabbing";
    window.actor.press(event.clientX, event.clientY);
  }
});
canvas.addEventListener("pointerup", event => {
  if (desired?.desktop && event.button === 0) releasePointer(false);
});
canvas.addEventListener("pointercancel", () => releasePointer(true));
canvas.addEventListener("lostpointercapture", () => releasePointer(true));
canvas.addEventListener("pointerleave", () => { if (!desired?.desktop) pressed = false; });
canvas.addEventListener("click", () => {
  if (desired?.desktop) return;
  if (pressed || hovered) window.actor.menu();
  pressed = false;
});
canvas.addEventListener("contextmenu", event => {
  event.preventDefault();
  if (hovered) window.actor.menu();
});

const yaw = {
  down: 0, "down-right": .78, right: 1.48, "up-right": 2.30,
  up: Math.PI, "up-left": -2.30, left: -1.48, "down-left": -.78,
};

function rollDrive(delta) {
  if (desired.phase === "walking") {
    const radius = .626 * innerHeight * camera.zoom / (camera.top - camera.bottom);
    rollAxis.set(Math.cos(stage.rotation.y), 0, -Math.sin(stage.rotation.y));
    rollStep.setFromAxisAngle(rollAxis, desired.speed * delta / radius);
    rollOrientation.premultiply(rollStep).normalize();
  }
  drive.quaternion.copy(stage.quaternion).invert().multiply(rollOrientation);
}

let lastFrame = 0;
function frame(time) {
  requestAnimationFrame(frame);
  if (time - lastFrame < 15 || document.hidden) return;
  const delta = lastFrame ? Math.min((time - lastFrame) / 1000, .09) : 0;
  lastFrame = time;
  if (!renderer) return;
  if (looking) looking.quaternion.copy(animatedHead);
  // Keep the body in sync with the web when a rendered frame arrives late.
  if (desired?.flight && current?.getClip().name === "swinging") {
    current.time = current.getClip().duration * desired.flight.progress;
    current.setEffectiveTimeScale(0);
  }
  mixer?.update(delta);
  if (desired?.desktop) {
    {
      const acrobatic = desired.category === "spider-man" && ["trick", "signature"].includes(desired.phase);
      const suspended = desired.category === "spider-man" && desired.phase === "hanging";
      const zoom = suspended ? .847 : acrobatic ? .927 : animationSettings?.[desired.phase]?.wide ? .84 : framing.zoom;
      if (Math.abs(zoom - camera.zoom) > .001) {
        camera.zoom = THREE.MathUtils.damp(camera.zoom, zoom, 13, delta);
        camera.updateProjectionMatrix();
      }
    }
    const travelling = desired.phase === "walking" || desired.phase === "glide";
    const angle = characters.get(desired.category)?.walkAngle;
    const heading = angle && ["left", "right"].includes(desired.direction)
      ? angle * Math.sign(yaw[desired.direction]) : yaw[desired.direction];
    const restYaw = treads ? .22 : Math.atan2(framing.x, framing.z);
    const targetYaw = desired.flight ? restYaw + .29*Math.sin(desired.flight.progress*Math.PI)
      : travelling && desired.category === "spider-man" ? restYaw + heading - .19*Math.sin(heading)
        : travelling ? heading : restYaw;
    const difference = targetYaw - stage.rotation.y;
    stage.rotation.y += Math.atan2(Math.sin(difference), Math.cos(difference)) *
      (1 - Math.exp(-(angle ? 7 : 11) * delta));
    if (looking) {
      animatedHead.copy(looking.quaternion);
      const glance = current?.getClip().name === "walking" ? current.time / current.getClip().duration : 0;
      const turn = THREE.MathUtils.smoothstep(glance, .29, .47) * (1 - THREE.MathUtils.smoothstep(glance, .59, .78));
      looking.rotation.y -= (.33 + .39 * turn) * Math.sin(stage.rotation.y);
    }
    if (treads && travelling) treads.update(delta * current.getEffectiveTimeScale());
    if (drive) rollDrive(delta);
  } else if (followMotion && desired?.phase === "idle" && !travel) {
    const animation = canvas.dataset.animation;
    const rotation = animation === "walking" ? 1.08 : animation === "idle" ? .31 : 0;
    stage.rotation.y = THREE.MathUtils.damp(stage.rotation.y, rotation * followMotion.facing, 13, delta);
  }
  alignWithWindow(delta);
  if (looking) stage.updateMatrixWorld(true);
  const onFloor = animationSettings?.[current?.getClip().name]?.floor;
  contactPatches(looking && !treads && !onFloor ? model : null, stage.position.y);
  drawWeb();
  if (desired?.desktop) {
    const cast = desired.flight || desired.phase === "signature" || desired.phase === "sleep_enter";
    const fraction = current ? current.time / current.getClip().duration : 0;
    drawSilk(desired, fraction, cast && screenPoint(wrist),
      desired.phase === "sleep_enter" && screenPoint(leftWrist), desired.corner && slingEnds());
  }
  renderer.render(scene, camera);
  if (pointer) readHover();
}
requestAnimationFrame(frame);
