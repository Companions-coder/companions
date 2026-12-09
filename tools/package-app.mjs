import { packager } from "@electron/packager";
import { copyFileSync, existsSync, readdirSync, readFileSync, writeFileSync } from "node:fs";
import path from "node:path";
import { fileURLToPath } from "node:url";

const dir = fileURLToPath(new URL("../", import.meta.url));
const metadata = JSON.parse(readFileSync(path.join(dir, "package.json"), "utf8"));
const version = metadata.devDependencies.electron;
const zipName = `electron-v${version}-win32-x64.zip`;
const cacheRoot = process.env.LOCALAPPDATA && path.join(process.env.LOCALAPPDATA, "electron", "Cache");
const cacheFolder = cacheRoot && existsSync(cacheRoot)
  ? readdirSync(cacheRoot, { withFileTypes: true }).find(entry =>
      entry.isDirectory() && existsSync(path.join(cacheRoot, entry.name, zipName)))
  : null;
const electronZipDir = cacheFolder ? path.join(cacheRoot, cacheFolder.name) : undefined;
const destination = process.env.SPIDER_COMPANION_DIST || path.join(dir, "dist", "Spider-Companion-Plugin");
const rendererName = "SpiderOverlayHost";
const [runtime] = await packager({
  dir,
  name: rendererName,
  executableName: rendererName,
  platform: "win32",
  arch: "x64",
  out: destination,
  electronVersion: version,
  electronZipDir,
  overwrite: true,
  asar: false,
  ignore: [/^\/(?:dist|test|references|\.git|\.codex|\.claude|\.opencode)(?:\/|$)/,
    /^\/\.omp(?:\/|$)/, /^\/tools\/(?!attach\.mjs$)/, /\/authoring(?:\/|$)/, /\/actions\.mp4$/],
});
const pathToRuntime = "./" + path.basename(runtime) + "/resources/app/";
for (const name of ["opencode", "omp"]) {
  writeFileSync(path.join(destination, name + ".mjs"),
    `export { default } from ${JSON.stringify(pathToRuntime + "hooks/" + name + ".mjs")};\n`);
}
writeFileSync(path.join(destination, "attach.mjs"), `import ${JSON.stringify(pathToRuntime + "tools/attach.mjs")};\n`);
writeFileSync(path.join(destination, "package.json"), JSON.stringify({
  name: metadata.name, version: metadata.version, private: true, type: "module",
  exports: { ".": "./opencode.mjs" },
  omp: { extensions: ["./omp.mjs"] },
}, null, 2) + "\n");
copyFileSync(path.join(dir, "README.md"), path.join(destination, "README.md"));
console.log(destination);
