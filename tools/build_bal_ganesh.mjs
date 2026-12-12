// Build the animated, lightweight desktop asset from the approved standing sculpt.
// Run with node tools/build_bal_ganesh.mjs. The source GLB is read-only.
import { readFile, mkdir, writeFile, rename } from "node:fs/promises";
import * as T from "three";
import { GLTFLoader } from "three/addons/loaders/GLTFLoader.js";
import { GLTFExporter } from "three/addons/exporters/GLTFExporter.js";
import { MeshoptSimplifier as simplify } from "three/addons/libs/meshopt_simplifier.module.js";
import { mergeGeometries } from "three/addons/utils/BufferGeometryUtils.js";
import { dressRig } from "./ganesh_rig.mjs";
import { finish } from "./ganesh_finish.mjs";
import { ganeshClips } from "./ganesh_motion.mjs";

const folder = new URL("../models/bal-ganesh/", import.meta.url);
const source = new URL("authoring/Standing.glb", folder);
const preview = process.argv.includes("--preview");
const art = new URL(preview ? "../build/bal/portrait/" : "../models/bal-ganesh/authoring/", import.meta.url);
async function load(url) {
  const file = await readFile(url);
  return (await new GLTFLoader().parseAsync(file.buffer.slice(file.byteOffset, file.byteOffset + file.length), "")).scene;
}
const [scene, portrait] = await Promise.all([load(source), load(new URL("Portrait.glb", art))]);
await simplify.ready;

// Edge collapse can leave tiny folded triangles on the curved cheek or temple.
// Relax just those vertices toward their neighbours in the local tangent plane.
// Keep the normals from the high-resolution sculpture for smooth shading.
function unfoldFace(geometry) {
  const { position, normal } = geometry.attributes;
  const index = geometry.index.array;
  const point = i => new T.Vector3().fromBufferAttribute(position, i);
  const axis = i => new T.Vector3().fromBufferAttribute(normal, i);
  const a = new T.Vector3(), b = new T.Vector3(), c = new T.Vector3(), outward = new T.Vector3();
  for (let pass = 0; pass < 16; pass++) {
    const seams = new Map();
    for (let i = 0; i < index.length; i += 3) {
      const x = index[i], y = index[i + 1], z = index[i + 2];
      a.fromBufferAttribute(position, x);
      b.fromBufferAttribute(position, y).sub(a);
      c.fromBufferAttribute(position, z).sub(a);
      outward.fromBufferAttribute(normal, x);
      if (b.cross(c).normalize().dot(outward) > .20) continue;
      for (const j of [x, y, z]) seams.set(j, new Set());
    }
    if (!seams.size) return;
    for (let i = 0; i < index.length; i += 3) {
      for (let k = 0; k < 3; k++) {
        seams.get(index[i + k])?.add(index[i + (k + 1) % 3]).add(index[i + (k + 2) % 3]);
      }
    }
    for (const [vertex, adjacent] of seams) {
      const p = point(vertex), delta = new T.Vector3();
      for (const j of adjacent) delta.add(point(j));
      delta.divideScalar(adjacent.size).sub(p).projectOnPlane(axis(vertex));
      p.addScaledVector(delta, .64);
      position.setXYZ(vertex, p.x, p.y, p.z);
    }
  }
  throw Error("Unresolved folds on the portrait");
}

function reduce(geo, name) {
  const { position, color } = geo.attributes;
  // Preserve the iris and its painted outline. Small repeated metal details
  // can use fewer facets than the silhouettes, fabric folds and fingers.
  // Shortcuts across the taper of a brow can sink beneath the forehead.
  if (geo.morphAttributes.position || name.startsWith("Arched brow")) return geo;
  const ratio = /^Fluted ear|^Tilak/.test(name) ? .55 : /^Face/.test(name) ? .13
    : /lash|stone|Ghunghroo|Woven|seed|piping/.test(name) ? .1 : .17;
  const input = geo.index.array;
  const target = 3 * Math.max(12, Math.floor(input.length / 3 * ratio));
  if (target >= input.length) return geo;
  const [indices] = color ? simplify.simplifyWithAttributes(input, position.array, 3,
    Float32Array.from({ length: color.count * 3 }, (_, i) => color.getComponent(Math.floor(i / 3), i % 3)),
    3, [.08, .08, .08], null, target, .045)
    : simplify.simplify(input, position.array, 3, target, .085);
  const [remap, count] = simplify.compactMesh(indices);
  const result = new T.BufferGeometry();
  result.setIndex(new T.BufferAttribute(indices, 1));
  for (const [key, attribute] of Object.entries(geo.attributes)) {
    const n = attribute.itemSize;
    const data = new attribute.array.constructor(count * n);
    for (let v = 0; v < remap.length; v++) {
      if (remap[v] >= count) continue;
      for (let j = 0; j < n; j++) data[n * remap[v] + j] = attribute.array[n * v + j];
    }
    result.setAttribute(key, new T.BufferAttribute(data, n, attribute.normalized));
  }
  if (name.startsWith("Face and trunk")) unfoldFace(result);
  return result;
}

const root = new T.Group();
root.name = "BalGanesh";
const joints = new Map();
function joint(name, parent, x, y, z) {
  const group = new T.Bone();
  group.name = name;
  const origin = new T.Vector3(x, y, z);
  const base = joints.get(parent)?.origin ?? new T.Vector3();
  group.position.copy(origin).sub(base);
  parent.add(group);
  joints.set(group, { origin, batches: new Map() });
  return group;
}
const waist = joint("Waist", root, 0, .665, 0);
const body = joint("Body", waist, 0, .795, 0);
const head = joint("Head", body, .017, 1.305, -.025);
const arms = [-1, 1].map(side => {
  const suffix = side > 0 ? "L" : "R";
  const x = side * .214;
  const shoulder = joint("Shoulder" + suffix, body, x, 1.133, -.012);
  const elbow = joint("Elbow" + suffix, shoulder, x, .892, -.012);
  const wrist = joint("Wrist" + suffix, elbow, x, .661, -.012);
  return { side, shoulder, elbow, wrist };
});
// The original fingers and the staff use the same grip axis.
const grip = joint("Grip", arms[0].wrist, -.278, .67, .021);
const staff = joint("Staff", grip, -.278, .67, .021);
const trousers = new Map();
const mats = {
  skin: new T.MeshStandardMaterial({color: "#f4b18c", name: "Complexion", roughness: .51}),
  gold: new T.MeshStandardMaterial({color: "#f5b944", name: "Beaded gold", metalness: .69, roughness: .27}),
  jade: new T.MeshPhysicalMaterial({color: "#08915f", name: "Jade", metalness: .19, clearcoat: .68, roughness: .18}),
  ruby: new T.MeshPhysicalMaterial({color: "#b90b22", name: "Ruby", metalness: .25, clearcoat: .62, roughness: .22}),
};
const sash = joint("Sash", waist, -.057, .744, .258);
const legs = [-1, 1].map((side, i) => {
  const suffix = i ? "L" : "R";
  const x = -.021 + side * .153;
  const hip = joint("Hip" + suffix, waist, x, .665, -.034);
  const knee = joint("Knee" + suffix, hip, x, .365, -.034);
  const foot = joint("Foot" + suffix, knee, x, .085, -.034);
  trousers.set(hip, []);
  return { side, hip, knee, foot };
});

function identify(name, geo) {
  if (/^(Honey lacquer|Etched bands|Hand engraved|Silk ties|Ghunghroo|Scarlet ribbon)/.test(name)) return staff;
  if (/^Staff hand/.test(name)) return grip;
  if (/^Hanging sash/.test(name)) return sash;
  if (/^(Crimson dhoti|Gold dhoti|Dark stitched|Gilded curved|Sculpted curled|Slipper|Turned lip)/.test(name)) {
    geo.computeBoundingBox();
    const limb = legs[Number(geo.boundingBox.getCenter(new T.Vector3()).x > 0)];
    return /^Crimson dhoti/.test(name) ? limb.hip : /^Gold dhoti/.test(name) ? limb.knee : limb.foot;
  }
  if (/^(Brocade|Saffron wrap|Scarlet waistband|Woven paisley|Silk waist)/.test(name)) return waist;
  return head;
}

function effect(name) {
  if (/^(Face and trunk|Vermilion chevron|Ivory tip|Nostril|Trunk )/.test(name)) return "Sway";
  if (/^(Eye |Upper eyelid|Lower eyelid|Fine kohl|Tapered eyelash|Silk reflection)/.test(name)) return "Blink";
  return "";
}

const smooth = T.MathUtils.smoothstep;
// The standing sculpt hides the upper end of each trouser leg under the
// waistband. Tuck the extra fabric in so that it stays covered on a stride.
function tuckWaist(geo) {
  const attr = geo.attributes.position;
  for (let i = 0; i < attr.count; i++) {
    const x = attr.getX(i), y = attr.getY(i), z = attr.getZ(i);
    const weight = smooth(y, .381, .648);
    attr.setXYZ(i, x - (x + .02) * .16 * weight, y, z * (1 - .36 * weight));
  }
}

function morph(name, geo) {
  if (effect(name) === "Blink") {
    const [closed] = geo.morphAttributes.position;
    if (!geo.morphTargetsRelative || !closed) throw Error("Missing closed eyelid for " + name);
    geo.morphAttributes = {};
    return closed;
  }
  const attribute = geo.attributes.position;
  const offset = new Float32Array(3 * attribute.count);
  for (let i = 0; i < attribute.count; i++) {
    const y = attribute.getY(i), z = attribute.getZ(i);
    const flex = smooth(z, .31, .443) * (1 - smooth(y, .966, 1.46));
    offset[3 * i] = .102 * flex;
    offset[3 * i + 1] = .025 * flex;
    offset[3 * i + 2] = -.012 * flex;
  }
  return new T.BufferAttribute(offset, 3);
}

const replaced = /^(Face and trunk|Arched brow|Eye |Fluted ear|Gold sleeper|Hanging gold|Seed gold|Ivory|Nostril|Fine kohl|Silk reflection|Tapered eyelash|Temple curl|Lower eyelid|Upper eyelid|Tilak|Trunk |Vermilion chevron|Collar band|Navratna collar|Haar|Heart pendant|Pendant)/;
for (const obj of [...scene.children.filter(o => !replaced.test(o.userData.name)), ...portrait.children]) {
  const name = obj.userData.name;
  obj.traverse(part => {
    if (!part.isMesh) return;
    if (/^(Bal Ganesh|Hip hand|Ankle|Bajuband|Bangle|Bracelet|Clasp|Embossed|Gem setting)/.test(name)) return;
    const parent = identify(name, part.geometry);
    const { origin, batches } = joints.get(parent);
    const geo = reduce(part.geometry, name);
    if (name.startsWith("Yajnopavita")) {
      // Refit the thread around the animated shoulder on the desktop torso.
      mats.thread = part.material;
      return;
    }
    if (name.startsWith("Crimson dhoti")) {
      tuckWaist(geo);
      trousers.get(parent).push({ geo, mat: part.material });
      return;
    }
    if (parent === staff || parent === grip) geo.translate(.6143, -1.14, -.645).translate(origin.x, origin.y, origin.z);
    const mode = effect(name);
    const shape = mode ? morph(name, geo) : null;
    geo.translate(-origin.x, -origin.y, -origin.z);
    const mat = part.material;
    const key = [mat.uuid, Boolean(geo.attributes.color), mode].join("/");
    if (!batches.has(key)) batches.set(key, { mat, mode, parts: [], shapes: [] });
    const batch = batches.get(key);
    batch.parts.push(geo);
    if (shape) batch.shapes.push(shape);
  });
}

const deforms = [];
const adjusted = new Map();
let triangles = 0, batches = 0;
for (const [group, data] of joints) {
  for (const { mat, mode, parts, shapes } of data.batches.values()) {
    const geo = mergeGeometries(parts);
    if (mode) {
      const delta = new Float32Array(geo.attributes.position.count * 3);
      let at = 0;
      for (const shape of shapes) {
        delta.set(shape.array, at);
        at += shape.array.length;
      }
      geo.morphTargetsRelative = true;
      geo.morphAttributes.position = [new T.BufferAttribute(delta, 3)];
    }
    if (!adjusted.has(mat)) {
      const material = mat.clone();
      if (/Marigold|Lemon gold|Honey|Zari/.test(mat.name)) {
        material.metalness = .62;
        material.roughness = .235;
      }
      if (/Malachite/.test(mat.name)) {
        material.roughness = .26;
        material.specularIntensity = .085;
      }
      if (/Dark lashes/.test(mat.name)) {
        material.roughness = .85;
        material.specularIntensity = 0;
        material.color.set("#27110c");
      }
      if (/Apricot/.test(mat.name)) material.roughness = .51;
      adjusted.set(mat, material);
    }
    const mesh = new T.Mesh(geo, adjusted.get(mat));
    mesh.name = group.name + (mode || "Part") + batches++;
    group.add(mesh);
    if (mode) deforms.push({ mesh, mode });
  }
}

dressRig({ root, waist, body, legs, arms, trousers, mats });
const animations = ganeshClips({ waist, body, head, staff, sash, legs, arms, deforms });
finish(root, process.argv.includes("--quick") ? 20 : 112);
root.scale.setScalar(.868);
// GLTFExporter's binary writer uses the browser FileReader API.
globalThis.FileReader = class {
  async readAsArrayBuffer(blob) {
    this.result = await blob.arrayBuffer();
    this.onloadend();
  }
};
const binary = await new GLTFExporter().parseAsync(root, { binary: true, animations });
const output = preview ? art : folder;
await mkdir(output, { recursive: true });
// Keep the live GLB readable until the replacement is completely written.
const staging = new URL(`.bal-ganesh-${process.pid}.tmp`, output);
await writeFile(staging, new Uint8Array(binary));
await rename(staging, new URL("bal-ganesh.glb", output));
triangles = batches = 0;
root.traverse(part => {
  if (part.isMesh) { triangles += part.geometry.index.count / 3; batches++; }
});
console.log({ triangles, batches, bytes: binary.byteLength, animations: animations.map(clip => clip.name) });
