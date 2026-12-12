import * as T from "three";

// Bake diffuse occlusion at build time. Orthographic depth maps from a
// Fibonacci sphere estimate visibility over the hemisphere of each vertex.
function occlusion(vertices, normals, faces, samples) {
  const size = 576, scale = size / 2.7;
  const v = vertices.length / 3;
  const f = n => new Float32Array(n);
  const u = f(v), w = f(v), z = f(v), sum = f(v), count = f(v), depth = f(size ** 2);
  for (let k = 0; k < samples; k++) {
    const dy = (k + .5) * 2 / samples - 1, angle = k * 2.3999632297;
    const r = Math.sqrt(1 - dy * dy), c = Math.cos(angle), s = Math.sin(angle);
    const dx = r * c, dz = r * s;
    for (let i = 0, j = 0; i < v; i++, j += 3) {
      const x = vertices[j], y = vertices[j + 1] - 1.135, d = vertices[j + 2];
      const forward = x * c + d * s;
      u[i] = size / 2 + (x * s - d * c) * scale;
      w[i] = size / 2 + (y * r - forward * dy) * scale;
      z[i] = forward * r + y * dy;
    }
    depth.fill(-10);
    for (let i = 0; i < faces.length; i += 3) {
      const a = faces[i], b = faces[i + 1], h = faces[i + 2];
      const x = u[a], y = w[a], x1 = u[b] - x, y1 = w[b] - y, x2 = u[h] - x, y2 = w[h] - y;
      const determinant = x1 * y2 - x2 * y1;
      if (Math.abs(determinant) < .00001) continue;
      const startX = Math.ceil(Math.min(x, u[b], u[h])), endX = Math.floor(Math.max(x, u[b], u[h]));
      const startY = Math.ceil(Math.min(y, w[b], w[h])), endY = Math.floor(Math.max(y, w[b], w[h]));
      for (let py = startY; py <= endY; py++) {
        for (let px = startX; px <= endX; px++) {
          const l = ((px - x) * y2 - (py - y) * x2) / determinant;
          const m = ((py - y) * x1 - (px - x) * y1) / determinant;
          if (l < 0 || m < 0 || l + m > 1) continue;
          const value = z[a] + l * (z[b] - z[a]) + m * (z[h] - z[a]);
          const p = py * size + px;
          if (value > depth[p]) depth[p] = value;
        }
      }
    }
    for (let i = 0, j = 0; i < v; i++, j += 3) {
      const dot = normals[j] * dx + normals[j + 1] * dy + normals[j + 2] * dz;
      if (dot <= .05) continue;
      const weight = dot * (1 + .45 * dy);
      count[i] += weight;
      const distance = depth[Math.round(w[i]) * size + Math.round(u[i])] - z[i];
      if (distance * dot > .0036) sum[i] += weight / (1 + (distance / .37) ** 2);
    }
  }
  for (let i = 0; i < v; i++) sum[i] /= count[i] || 1;
  const smooth = f(v);
  for (let pass = 0; pass < 2; pass++) {
    count.fill(0);
    smooth.fill(0);
    for (let j = 0; j < faces.length; j += 3) {
      const a = faces[j], b = faces[j + 1], h = faces[j + 2];
      smooth[a] += sum[b] + sum[h];
      smooth[b] += sum[h] + sum[a];
      smooth[h] += sum[a] + sum[b];
      count[a] += 2; count[b] += 2; count[h] += 2;
    }
    for (let i = 0; i < v; i++) sum[i] = .49 * sum[i] + .51 * smooth[i] / (count[i] || 1);
  }
  return sum;
}

const gauss = (x, r) => Math.exp(-((x / r) ** 2));
const smooth = T.MathUtils.smoothstep;
const warm = new T.Color("#ffe2be");
const deep = new T.Color("#6f261a");

function paint(mesh, color, x, y, z, shadow) {
  const mat = mesh.material.name;
  const skin = /Apricot|Complexion|Peach/.test(mat);
  if (skin && y > 1.27) {
    // Keep the portrait's painted blush and soft sockets in shade.
    const lid = gauss(Math.abs(x - .017) - .171, .105) * gauss(y - 1.555, .084) * smooth(z, .13, .23);
    shadow *= .56 * (1 - .86 * lid);
    if (z > .353 && y < 1.46) {
      const folds = Math.sin(148 * y - 92 * (x - .01) ** 2);
      color.multiplyScalar(1 + .032 * folds * smooth(z, .38, .51));
    }
  }
  if (mesh.name === "Belly" && z > .19) {
    color.lerp(warm, gauss(x + .07, .19) * gauss(y - .926, .152) * .60);
    color.lerp(deep, gauss(x + .022, .016) * gauss(y - .875, .011) * .7);
  }
  if (/Malachite/.test(mat)) shadow *= .27;
  if (/Auburn/.test(mat)) {
    const strand = Math.sin(105 * Math.atan2(z + .08, x - .017) + 14 * y);
    color.multiplyScalar(.74 + strand * .09);
  }
  if (/Sindoor|Kesariya|Sash/.test(mat)) {
    const fold = Math.sin(28 * y + 12 * x + 9 * z) * Math.sin(15 * y - 6 * x);
    color.multiplyScalar(.92 + .16 * fold);
    if (/Sindoor/.test(mat)) color.g += .008;
  }
  if (/Marigold|Beaded gold|Lemon gold|Honey/.test(mat)) {
    color.multiplyScalar(1.03 - .12 * Math.sin(y * 22 + x * 7));
    shadow *= .56;
  }
  if (/Window light/.test(mat)) return;
  const light = Math.max(.115, 1 - shadow * (skin ? 1.07 : 1.24));
  color.r *= light ** (skin ? .76 : 1);
  color.g *= light ** 1.08;
  color.b *= light ** 1.16;
}

export function finish(root, samples = 88) {
  root.updateMatrixWorld(true);
  const vertices = [], normals = [], faces = [], meshes = [];
  const p = new T.Vector3(), n = new T.Vector3();
  root.traverse(mesh => {
    if (!mesh.isMesh) return;
    const geo = mesh.geometry;
    const start = vertices.length / 3;
    meshes.push({ mesh, start });
    const normalMatrix = new T.Matrix3().getNormalMatrix(mesh.matrixWorld);
    for (let i = 0; i < geo.attributes.position.count; i++) {
      mesh.getVertexPosition(i, p).applyMatrix4(mesh.matrixWorld);
      n.fromBufferAttribute(geo.attributes.normal, i);
      if (mesh.isSkinnedMesh) {
        const skin = geo.attributes.skinIndex, weights = geo.attributes.skinWeight;
        const m = new T.Matrix4(), normal = new T.Vector3();
        for (let j = 0; j < 2; j++) {
          const index = skin.getComponent(i, j);
          m.multiplyMatrices(mesh.skeleton.bones[index].matrixWorld, mesh.skeleton.boneInverses[index]);
          normal.addScaledVector(n.clone().transformDirection(m), weights.getComponent(i, j));
        }
        n.copy(normal).normalize();
      } else n.applyNormalMatrix(normalMatrix);
      vertices.push(p.x, p.y, p.z);
      normals.push(n.x, n.y, n.z);
    }
    for (const vertex of geo.index.array) faces.push(vertex + start);
  });
  const shading = occlusion(new Float32Array(vertices), new Float32Array(normals), new Uint32Array(faces), samples);
  const c = new T.Color();
  for (const { mesh, start } of meshes) {
    const mat = mesh.material;
    const { color, position } = mesh.geometry.attributes;
    const out = new T.Uint16BufferAttribute(new Uint16Array(position.count * 3), 3, true);
    for (let i = 0; i < position.count; i++) {
      if (color) c.fromBufferAttribute(color, i);
      else c.setRGB(1, 1, 1);
      const j = (start + i) * 3;
      paint(mesh, c, vertices[j], vertices[j + 1], vertices[j + 2], shading[start + i]);
      out.setXYZ(i, Math.min(1, c.r), Math.min(1, c.g), Math.min(1, c.b));
    }
    mesh.geometry.setAttribute("color", out);
    mat.vertexColors = true;
  }
}
