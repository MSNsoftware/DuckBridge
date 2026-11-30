import assert from "node:assert/strict";
import { readFileSync } from "node:fs";
import test from "node:test";

const tauri = JSON.parse(readFileSync(new URL("../src-tauri/tauri.conf.json", import.meta.url), "utf8"));
const workflow = readFileSync(new URL("../.github/workflows/release.yml", import.meta.url), "utf8");

test("Windows installer includes the offline WebView2 runtime", () => {
  assert.equal(tauri.bundle.windows.webviewInstallMode.type, "offlineInstaller");
});

test("only Windows MSI and NSIS bundle targets are enabled", () => {
  assert.deepEqual(tauri.bundle.targets, ["msi", "nsis"]);
});

test("runtime and installed server dependencies are bundled as Tauri resources", () => {
  for (const resource of [
    "../server/runtime/python/",
    "../server/runtime/node/",
    "../server/node_modules/",
  ]) {
    assert.ok(tauri.bundle.resources.includes(resource), `missing Tauri resource: ${resource}`);
  }
});

test("release workflow builds Windows only", () => {
  assert.match(workflow, /^  build-windows:\s*\n    runs-on: windows-latest$/m);
  assert.doesNotMatch(workflow, /^  build-linux:/m);
  assert.doesNotMatch(workflow, /bundle\/\*\*\/\*\.(?:AppImage|deb)/);
  assert.match(workflow, /needs:\s*\[build-windows\]/);
  assert.match(workflow, /run: npm run prepare:windows-runtime/);
});

test("active app manifests use version 0.1.8", () => {
  const packageJson = JSON.parse(readFileSync(new URL("../package.json", import.meta.url), "utf8"));
  const lockJson = JSON.parse(readFileSync(new URL("../package-lock.json", import.meta.url), "utf8"));
  const cargoToml = readFileSync(new URL("../src-tauri/Cargo.toml", import.meta.url), "utf8");
  const cargoLock = readFileSync(new URL("../src-tauri/Cargo.lock", import.meta.url), "utf8");

  assert.equal(packageJson.version, "0.1.8");
  assert.equal(lockJson.version, "0.1.8");
  assert.equal(lockJson.packages[""].version, "0.1.8");
  assert.equal(tauri.version, "0.1.8");
  assert.match(cargoToml, /^version = "0\.1\.8"$/m);
  assert.match(cargoLock, /\[\[package\]\]\r?\nname = "duckbridge-desktop"\r?\nversion = "0\.1\.8"/);
});
