import * as THREE from "three";
import { GLTFLoader } from "three/addons/loaders/GLTFLoader.js";
import { gsap } from "gsap";

const canvas = document.querySelector("#view");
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
const laptopPhases = new Set(["typing", "working", "checking"]);
const camera = new THREE.OrthographicCamera();
const target = new THREE.Vector3(0, .94, 0);
const desktopView = { x: 2.25, y: 2.05, z: 7, targetY: .94, zoom: 1 };
const deskView = { x: 4.3, y: 3.05, z: 6.0, targetY: .745, zoom: 1.23 };
const framing = { ...desktopView };
let framingDesk = false;
camera.near = .1;
camera.far = 50;
pointCamera();
scene.add(new THREE.HemisphereLight("#eff4fb", "#5e3d45", 2.45));
const keyLight = new THREE.DirectionalLight("#fff1e6", 2.4);
const rimLight = new THREE.DirectionalLight("#6b93ff", 2.2);
keyLight.position.set(-3, 4, 5);
rimLight.position.set(2, 3, -4);
scene.add(keyLight, rimLight);

const loader = new GLTFLoader();
const manifest = fetch("/manifest.json").then(response => response.json());
let renderer;
let desired;
let model;
let wrist;
let pelvis;
let mixer;
let current;
let clips;
let animationSettings;
let assetRequest = 0;
let loadingId;
let travel;
let followMotion;
let lastWork;
let stageY = 0;
let supportOffset = 0;
let pointer = null;
let hovered = false;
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
  const w = innerWidth;
  const h = innerHeight;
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
  stage.remove(model);
  dispose(model);
  model = null;
  wrist = null;
  pelvis = null;
  feet.length = 0;
  current = null;
}

function play(phase, duration) {
  canvas.dataset.animation = phase;
  if (!mixer) return;
  const clip = clips.get(phase) || clips.get("idle");
  if (!clip) return;
  const previous = current;
  const next = mixer.clipAction(clip);
  if (previous === next) return;
  const loop = animationSettings[phase]?.loop ?? true;
  next.reset().setLoop(loop ? THREE.LoopRepeat : THREE.LoopOnce, loop ? Infinity : 1);
  next.clampWhenFinished = !loop;
  next.setEffectiveTimeScale(!loop && duration ? clip.duration * 1000 / duration : 1);
  next.setEffectiveWeight(1).play();
  if (previous) previous.crossFadeTo(next, .19, false);
  current = next;
}

function present() {
  if (!desired) return;
  const { anchor, phase } = desired;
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

async function loadModel(id) {
  if (!renderer) return;
  const request = ++assetRequest;
  loadingId = id;
  try {
    const catalog = await manifest;
    const entry = catalog.models.find(item => item.id === id);
    if (!entry) throw new Error("Model is unavailable.");
    const asset = await loader.loadAsync(`/models/${entry.file}`);
    if (request !== assetRequest) {
      dispose(asset.scene);
      return;
    }
    destroyModel();
    model = asset.scene;
    model.traverse(node => {
      if (!node.isBone) return;
      const name = node.name.replaceAll(".", "");
      if (name === "HandR") wrist = node;
      else if (name === "Pelvis") pelvis = node;
      else if (name === "FootL" || name === "FootR") feet.push(node);
    });
    model.updateMatrixWorld(true);
    stage.add(model);
    clips = new Map(asset.animations.map(clip => [clip.name, clip]));
    animationSettings = catalog.animations;
    mixer = new THREE.AnimationMixer(model);
    fallback.hidden = true;
    canvas.dataset.model = id;
    present();
  } catch (error) {
    console.error("Could not load companion model", error);
    if (request === assetRequest) fallback.hidden = false;
  }
}

window.actor.onState(state => {
  if (desired?.key !== state.key || state.phase === "idle") lastWork = null;
  if (state.phase === "working") {
    lastWork ||= state.phase;
  } else if (laptopPhases.has(state.phase) || state.phase === "browsing" || state.phase === "researching") {
    lastWork = state.phase;
  }
  desired = state;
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

function alignWithWindow(delta) {
  let nextOffset = 0;
  if (Number.isFinite(desired?.edge) && !travel) {
    let projectedY = Infinity;
    if (canvas.dataset.animation === "perched") {
      for (const foot of feet) {
        foot.getWorldPosition(contact);
        // Contact is at the boot sole, below the ankle pivot.
        contact.y -= .096;
        contact.z += .04;
        projectedY = Math.min(projectedY, contact.project(camera).y);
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
  supportOffset = THREE.MathUtils.damp(supportOffset, nextOffset, 24, delta);
  stage.position.y = stageY + supportOffset;
}

function setHovered(next) {
  if (next === hovered) return;
  hovered = next;
  canvas.style.cursor = hovered ? "pointer" : "default";
  window.actor.hover(hovered);
}

function readHover() {
  const gl = renderer.getContext();
  const x = Math.floor(pointer.x * gl.drawingBufferWidth / innerWidth);
  const y = gl.drawingBufferHeight - 1 - Math.floor(pointer.y * gl.drawingBufferHeight / innerHeight);
  if (x < 0 || y < 0 || x >= gl.drawingBufferWidth || y >= gl.drawingBufferHeight) {
    setHovered(false);
    return;
  }
  // Read the composited model alpha, including the current pose and props.
  gl.readPixels(x, y, 1, 1, gl.RGBA, gl.UNSIGNED_BYTE, pixel);
  setHovered(pixel[3] > 100);
}

window.actor.onPointer(position => {
  pointer = position;
  if (!pointer) setHovered(false);
});
document.addEventListener("visibilitychange", () => {
  if (document.hidden) {
    pointer = null;
    setHovered(false);
  }
});
canvas.addEventListener("click", () => {
  if (hovered) window.actor.menu();
});

let lastFrame = 0;
function frame(time) {
  requestAnimationFrame(frame);
  if (time - lastFrame < 32 || document.hidden || !renderer) return;
  const delta = lastFrame ? Math.min((time - lastFrame) / 1000, .09) : 0;
  lastFrame = time;
  mixer?.update(delta);
  alignWithWindow(delta);
  if (followMotion && desired?.phase === "idle" && !travel) {
    const animation = canvas.dataset.animation;
    const rotation = animation === "walking" ? 1.08 : animation === "idle" ? .31 : 0;
    stage.rotation.y = THREE.MathUtils.damp(stage.rotation.y, rotation * followMotion.facing, 13, delta);
  }
  drawWeb();
  renderer.render(scene, camera);
  if (pointer) readHover();
}
requestAnimationFrame(frame);
