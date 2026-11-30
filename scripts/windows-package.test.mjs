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
  const windowsJob = workflow.match(/\n  build-windows:\r?\n([\s\S]*?)(?=\n  [\w-]+:|$)/)?.[1] || "";
  assert.match(windowsJob, /^    runs-on: windows-latest$/m);
  assert.doesNotMatch(workflow, /^  build-linux:/m);
  assert.doesNotMatch(workflow, /bundle\/\*\*\/\*\.(?:AppImage|deb)/);
  assert.match(workflow, /needs:\s*\[build-windows\]/);
  assert.match(workflow, /run: npm run prepare:windows-runtime/);
});

test("active app manifests agree on a stable release version", () => {
  const packageJson = JSON.parse(readFileSync(new URL("../package.json", import.meta.url), "utf8"));
  const lockJson = JSON.parse(readFileSync(new URL("../package-lock.json", import.meta.url), "utf8"));
  const cargoToml = readFileSync(new URL("../src-tauri/Cargo.toml", import.meta.url), "utf8");
  const cargoLock = readFileSync(new URL("../src-tauri/Cargo.lock", import.meta.url), "utf8");

  const version = packageJson.version;
  assert.match(version, /^\d+\.\d+\.\d+$/);
  assert.equal(lockJson.version, version);
  assert.equal(lockJson.packages[""].version, version);
  assert.equal(tauri.version, version);
  const escapedVersion = version.replaceAll(".", "\\.");
  assert.match(cargoToml, new RegExp(`^version = "${escapedVersion}"\\r?$`, "m"));
  assert.match(cargoLock, new RegExp(`\\[\\[package\\]\\]\\r?\\nname = "duckbridge-desktop"\\r?\\nversion = "${escapedVersion}"`));
});
