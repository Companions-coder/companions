import { packager } from "@electron/packager";
import { copyFileSync, existsSync, mkdirSync, readdirSync, readFileSync, writeFileSync } from "node:fs";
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
const plugin = process.argv.includes("--plugin");
const destination = plugin
  ? process.env.SPIDER_COMPANION_DIST || path.join(dir, "dist", "Spider-Companion-Plugin")
  : path.join(dir, "dist", "Companions");
const rendererName = plugin ? "SpiderOverlayHost" : metadata.productName;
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
  // Only application folders belong in a bundle. The website archive,
  // build logs and local references must stay out even in a non-clean checkout.
  ignore: [
    /^\/(?!(?:app|build|models|node_modules|tools|hooks)(?:\/|$)|(?:package\.json|LICENSE|NOTICE\.md)$)/,
    /^\/build\/(?!overlay\.js$)/,
    plugin ? /^\/tools\/(?!attach\.mjs$)/ : /^\/(?:tools|hooks)(?:\/|$)/,
    plugin ? /^\/models\/(?!spider-man(?:\/|$))/ : /^\/models\/ganesha(?:\/|$)/,
    /^\/models\/README\.md$/, /\/authoring(?:\/|$)/, /\/(?:actions\.mp4|preview\.png)$/,
    /\/(?:\.env(?:\..*)?|[^/]+\.(?:log|tmp|zip))$/,
  ],
});
if (plugin) {
  const appPackage = path.join(runtime, "resources", "app", "package.json");
  writeFileSync(appPackage, JSON.stringify({ ...metadata, name: "spider-companion", main: "app/main.mjs" }, null, 2) + "\n");
  const pathToRuntime = "./" + path.basename(runtime) + "/resources/app/";
  for (const name of ["opencode", "omp"]) {
    writeFileSync(path.join(destination, name + ".mjs"),
      `export { default } from ${JSON.stringify(pathToRuntime + "hooks/" + name + ".mjs")};\n`);
  }
  writeFileSync(path.join(destination, "attach.mjs"), `import ${JSON.stringify(pathToRuntime + "tools/attach.mjs")};\n`);
  writeFileSync(path.join(destination, "package.json"), JSON.stringify({
    name: "spider-companion", version: metadata.version, private: true, license: metadata.license, type: "module",
    exports: { ".": "./opencode.mjs" },
    omp: { extensions: ["./omp.mjs"] },
  }, null, 2) + "\n");
}
copyFileSync(path.join(dir, "docs", plugin ? "Plugin.md" : "Windows.md"), path.join(destination, "README.md"));
for (const name of ["LICENSE", "NOTICE.md"]) {
  copyFileSync(path.join(dir, name), path.join(destination, name));
}
const licenses = path.join(destination, "licenses");
mkdirSync(licenses, { recursive: true });
for (const name of ["electron", "three", "koffi"]) {
  const source = name === "koffi" ? "LICENSE.txt" : "LICENSE";
  copyFileSync(path.join(dir, "node_modules", name, source), path.join(licenses, name + ".txt"));
}
console.log(destination);
