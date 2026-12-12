// Run with Electron after rebuilding the three GLBs.
const { app, BrowserWindow } = require("electron");
const { buildSync } = require("esbuild");
const fs = require("node:fs");
const path = require("node:path");

const out = path.resolve("models/spider-man");
const work = path.resolve("build/spider-previews");
fs.mkdirSync(work, { recursive: true });
app.setPath("userData", path.join(work, "profile"));

async function renderCast(actors, THREE, GLTFLoader) {
  const renderer = new THREE.WebGLRenderer({ alpha: true, antialias: true, preserveDrawingBuffer: true });
  renderer.setSize(860, 860);
  renderer.toneMapping = THREE.ACESFilmicToneMapping;
  renderer.toneMappingExposure = 1.05;
  const scene = new THREE.Scene();
  scene.add(new THREE.HemisphereLight("#eff4fb", "#5e3d45", 2.45));
  for (const [color, strength, x, y, z] of [["#fff1e6", 2.4, -3, 4, 5], ["#6b93ff", 2.2, 4, 3, -4]]) {
    const light = new THREE.DirectionalLight(color, strength);
    light.position.set(x, y, z);
    scene.add(light);
  }
  const camera = new THREE.OrthographicCamera(-1.07, 1.07, 1.07, -1.07, .1, 40);
  const target = new THREE.Vector3(0, .94, 0);
  function canvas(w, h, color) {
    const elem = document.createElement("canvas");
    elem.width = w;
    elem.height = h;
    const ctx = elem.getContext("2d");
    if (color) {
      ctx.fillStyle = color;
      ctx.fillRect(0, 0, w, h);
    }
    return ctx;
  }
  const grid = canvas(3152, 1504, "#e9edf6");
  const hero = canvas(1536, 684, "#f9faff");
  const tray = canvas(160, 160);
  grid.fillStyle = "#162037";
  grid.font = "bold 54px Segoe UI";
  grid.fillText("Tiny Spider-Man companions", 56, 85);
  grid.textAlign = "right";
  grid.font = "600 26px Segoe UI";
  grid.fillText("CLASSIC     /     MILES MORALES     /     SPIDER-GWEN", 3096, 78);
  grid.textAlign = "center";
  const angles = [["Front",0,0],["Front ¾",37,6],["Right",90,0],["Rear ¾",137,4],
                  ["Back",180,0],["Left",-90,0],["Top",0,90],["Low angle",-27,-9]];
  const names = ["Classic", "Miles Morales", "Spider-Gwen"];
  for (const [i, actor] of actors.entries()) {
    const raw = Uint8Array.from(atob(actor), c => c.charCodeAt(0));
    const asset = await new GLTFLoader().parseAsync(raw.buffer, "");
    scene.add(asset.scene);
    const y = 132 + i*450;
    grid.fillStyle = i === 1 ? "#d9e0ed" : "#f9faff";
    grid.beginPath();
    grid.roundRect(48, y, 3056, 433, 18);
    grid.fill();
    function shoot(angle, pitch) {
      const a = angle*Math.PI/180, p = pitch*Math.PI/180;
      camera.position.set(7*Math.sin(a)*Math.cos(p), 7*Math.sin(p), 7*Math.cos(a)*Math.cos(p)).add(target);
      camera.lookAt(target);
      renderer.render(scene, camera);
      return renderer.domElement;
    }
    for (const [j, [label, angle, pitch]] of angles.entries()) {
      const frame = shoot(angle, pitch);
      grid.drawImage(frame, 48+j*382, y, 382, 382);
      grid.fillStyle = "#263454";
      grid.font = "600 26px Segoe UI";
      grid.fillText(label, 239+j*382, y+400);
      if (!i && !j) tray.drawImage(frame, 244, 16, 372, 372, 0, 0, 160, 160);
    }
    const mixer = new THREE.AnimationMixer(asset.scene);
    const clip = asset.animations.find(c => c.name === (i === 2 ? "wave" : "signature"));
    mixer.clipAction(clip).play();
    mixer.setTime(clip.duration*[.45, .40, .46][i]);
    const x = i*512;
    hero.fillStyle = ["#dfebff", "#fbe4ea", "#ece4ff"][i];
    hero.fillRect(x, 0, 512, 684);
    const frame = shoot([12,-14,-8][i], 5);
    hero.save();
    hero.beginPath();
    hero.rect(x, 0, 512, 601);
    hero.clip();
    hero.drawImage(frame, x-46, 0, 604, 604);
    hero.restore();
    hero.fillStyle = "#182338";
    hero.textAlign = "center";
    hero.font = "600 37px Segoe UI";
    hero.fillText(names[i], x+256, 630);
    scene.remove(asset.scene);
  }
  return [hero, tray, grid].map(ctx => ctx.canvas.toDataURL().split(",")[1]);
}

app.whenReady().then(async () => {
  buildSync({
    stdin: {
      contents: "import * as THREE from 'three'; import {GLTFLoader} from 'three/addons/loaders/GLTFLoader.js';" +
        "window.review=actors=>(" + renderCast.toString() + ")(actors, THREE, GLTFLoader)",
      resolveDir: process.cwd(),
    },
    bundle: true, outfile: path.join(work, "review.js"),
  });
  const html = path.join(work, "review.html");
  fs.writeFileSync(html, '<meta charset="utf-8"><script src="review.js"></script>');
  const window = new BrowserWindow({ show: false });
  await window.loadFile(html);
  const actors = ["classic", "miles", "gwen"].map(id => fs.readFileSync(path.join(out, id+".glb"), "base64"));
  const images = await window.webContents.executeJavaScript("review(" + JSON.stringify(actors) + ")");
  ["preview.png", "tray.png", "authoring/Turnaround.png"].forEach((file, i) => {
    fs.writeFileSync(path.join(out, file), Buffer.from(images[i], "base64"));
  });
  window.destroy();
  app.quit();
}).catch(error => { console.error(error); app.exit(1); });
