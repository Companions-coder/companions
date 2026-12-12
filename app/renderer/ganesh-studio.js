import * as THREE from "three";

// Small contact patches stay beneath the shoes. Their opacity is below the
// hit-test threshold so the desktop remains clickable between the feet.
export function contactShadows(scene) {
  const side = 64;
  const data = new Uint8Array(side * side * 4);
  for (let y = 0; y < side; y++) {
    for (let x = 0; x < side; x++) {
      const r = ((x - 31.5) ** 2 + (y - 31.5) ** 2) / 1024;
      data[(y * side + x) * 4 + 3] = 255 * Math.max(0, 1 - r) ** 3;
    }
  }
  const map = new THREE.DataTexture(data, side, side);
  map.magFilter = THREE.LinearFilter;
  map.needsUpdate = true;
  const shadows = ["FootL", "FootR"].map(name => {
    const sprite = new THREE.Sprite(new THREE.SpriteMaterial({ map, depthWrite: false }));
    sprite.scale.set(.72, .085, 1);
    sprite.visible = false;
    scene.add(sprite);
    return { name, sprite, point: new THREE.Vector3() };
  });
  return (root, base) => {
    for (const { name, sprite, point } of shadows) {
      sprite.visible = !!root;
      if (!root) continue;
      const foot = root.getObjectByName(name);
      point.set(0, 0, .042).applyMatrix4(foot.matrixWorld);
      sprite.position.set(point.x, base + .005, -.5);
      sprite.material.opacity = .19 * (1 - THREE.MathUtils.smoothstep(point.y - base, .077, .20));
    }
  };
}

// Small luminous panels for polished gold and eye reflections. The environment
// contributes to lighting only. The transparent background stays untouched.
export function studioMap() {
  const w = 256, h = w / 2;
  const data = new Float32Array(w * h * 4);
  const panels = [
    [-.84, .59, .8, .24, 9.5], [.84, .22, .43, .18, 6],
    [.35, .73, -.8, .21, 11], [-.92, -.14, -.6, .18, 4],
  ].map(([x, y, z, size, gain]) => [new THREE.Vector3(x, y, z).normalize(), size, gain]);
  for (let y = 0; y < h; y++) {
    const el = ((y + .5) / h - .5) * Math.PI;
    for (let x = 0; x < w; x++) {
      const az = ((x + .5) / w - .5) * Math.PI * 2;
      const v = new THREE.Vector3(Math.cos(el) * Math.cos(az), Math.sin(el), Math.cos(el) * Math.sin(az));
      let light = .14 + .17 * Math.max(v.y, 0);
      for (const [normal, size, intensity] of panels) {
        light += intensity * THREE.MathUtils.smoothstep(v.dot(normal), 1 - size * size, 1 - size * size * .72);
      }
      const index = (y * w + x) * 4;
      data[index] = light;
      data[index + 1] = light * .935;
      data[index + 2] = light * .85;
      data[index + 3] = 1;
    }
  }
  const map = new THREE.DataTexture(data, w, h, THREE.RGBAFormat, THREE.FloatType);
  map.mapping = THREE.EquirectangularReflectionMapping;
  map.needsUpdate = true;
  return map;
}
