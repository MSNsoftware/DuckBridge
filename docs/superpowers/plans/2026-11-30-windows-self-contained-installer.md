# Windows Self-Contained Installer Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Make the next x64 Windows release a responsive, self-contained DuckBridge installation that needs no separately installed Python, Python packages, Node.js, `jsdom`, or WebView2.

**Architecture:** The Windows build stages an isolated CPython embeddable runtime with the locked server requirements, the official Node.js runtime with locked `jsdom`, and Tauri's offline WebView2 installer. Tauri resources carry these files; Rust selects the packaged runtimes and launches FastAPI without runtime package installation, off the WebView UI thread, and waits for `/health`. The release workflow publishes only Windows MSI/NSIS artifacts.

**Tech Stack:** Tauri 2 / Rust, React 19 / TypeScript, FastAPI / Python 3.13.17, Node.js 24.22.3, PowerShell, GitHub Actions.

**Spec:** `docs/superpowers/specs/2026-11-30-unresponsive-startup-design.md`

## Global Constraints

- Next release version: `0.1.8`; keep `package.json`, `src-tauri/tauri.conf.json`, and `src-tauri/Cargo.toml` aligned.
- Runtime target: Windows x64; CPython `3.13.17` and Node.js `24.22.3` x64.
- Installer targets: MSI and NSIS only; WebView2 install mode is `offlineInstaller`.
- Stage Python packages from `server/requirements.txt` and Node packages from `server/package-lock.json`; never install packages during production startup.
- Do not create a release tag, commit, or push. The user must test the installer and explicitly approve publishing.
- The gateway still needs network access to Duck.ai after installation.

## Review Focus

- Missing or corrupt packaged Python/Node files: fail promptly with a useful log/UI error; test runtime path resolution with present and absent files.
- Missing Python wheels or `jsdom` in staged resources: stop the Windows preparation step; test the staging script's import/require validation.
- A slow/cold FastAPI launch: keep the UI responsive and do not claim the server is ready until `/health` succeeds; test a local delayed and failing health endpoint.
- Unexpected FastAPI process exit or occupied port: release lifecycle state/locks and show failure rather than a false running state; test helper/lifecycle transitions.
- Windows build/release target drift: block release if Linux artifacts or the wrong app version are configured; validate the Windows-only target and version manifest.

---

### Task 1: Stage and validate the Windows runtimes

**Files:**
- Create: `scripts/prepare-windows-runtime.ps1`
- Modify: `package.json`
- Modify: `.gitignore`
- Generate (ignored build output): `server/runtime/python/`, `server/runtime/node/`
- Test: preparation script's final Python import and Node `require('jsdom')` checks

**Interfaces:**
- Produces `npm run prepare:windows-runtime`, which stages the artifacts at stable paths consumed by the Tauri resource config.
- CPython path: `server/runtime/python/python.exe`; vendored packages: `server/runtime/python/Lib/site-packages`.
- Node path: `server/runtime/node/node.exe`; `jsdom` remains at `server/node_modules/jsdom`.

- [ ] **Step 1: Add the stage-validation checks and run against an empty staging directory**

The script must reject non-Windows/non-x64 execution, pin CPython `3.13.17` and Node.js `24.22.3`, verify downloaded archive checksums, create the runtime directories, and finish by importing `uvicorn`, `fastapi`, `requests`, `dotenv`, `pydantic`, and `socks` with staged Python and requiring `jsdom` with staged Node. Before the staging implementation exists, run it and confirm it fails because the required script/artifacts are missing.

- [ ] **Step 2: Implement deterministic runtime preparation**

Download the official CPython `3.13.17` x64 embeddable archive and official Node.js `24.22.3` x64 zip. Install `server/requirements.txt` into the embeddable runtime's `Lib/site-packages` using the Windows CI build Python (not the embedded runtime's unsupported pip workflow). Add `Lib\\site-packages` and `import site` to the CPython `._pth` file. Run `npm ci --prefix server` and copy the Node executable and its license to `server/runtime/node/`. Do not put either generated runtime directory in Git.

- [ ] **Step 3: Run the runtime preparation and verify the exact payload**

Run: `npm run prepare:windows-runtime`
Expected: exit code 0; packaged Python imports every required module; packaged Node reports `v24.22.3` and can `require('jsdom')`; generated paths match the Interfaces above.

---

### Task 2: Make backend lifecycle responsive and package-aware

**Files:**
- Modify: `src-tauri/src/main.rs`
- Modify: `src/App.tsx`
- Modify: `src/App.css` only if a new startup-state style is needed
- Test: Rust unit tests in `src-tauri/src/main.rs`
- Verify: `npm run build`, `cargo test --manifest-path src-tauri/Cargo.toml`

**Interfaces:**
- Runtime resolution starts from the resolved bundled server directory and checks `runtime/python/python.exe` and `runtime/node/node.exe`.
- Production startup returns `Result<(), String>` only after the child is healthy; timeout is at most 30 seconds.
- Keep `/health` as the readiness contract; no API route or payload changes.

- [ ] **Step 1: Add failing tests for bundled runtime lookup**

Test that the resolver finds the packaged Python and Node paths under a fake `_up_/server` tree and returns an actionable error when either file is absent. Run `cargo test --manifest-path src-tauri/Cargo.toml` and verify the new cases fail before the helper is implemented.

- [ ] **Step 2: Add failing tests for bounded backend readiness**

Use a local test HTTP listener to verify readiness succeeds after `/health` begins returning success and fails within the configured 30-second bound on a non-success/unavailable service. Run the focused Rust tests and verify they fail before the readiness helper is implemented.

- [ ] **Step 3: Implement production runtime resolution and remove startup installs**

Prefer the bundled runtimes for production; keep system-runtime lookup only for development builds. Remove `pip install` and `npm install` from production `do_start`. Validate bundled imports before process spawn and return a readable log/command error for absent or broken runtime resources. Set `NODE_PATH` to the bundled server's `node_modules` directory.

- [ ] **Step 4: Move all long start/restart/recovery work off Tauri's UI thread**

Run process preflight, spawn, health wait, restart, and tray-triggered lifecycle operations via Tauri's blocking worker facility. Do not retain the server-state mutex while waiting for HTTP health. Make supervisor recovery use the same background lifecycle path. Preserve explicit stop and Windows Job Object behavior.

- [ ] **Step 5: Report startup and failures in the UI**

Add a localized starting message/state; route the automatic-start rejection to a visible error/toast instead of swallowing it. Keep the running state false until `/health` succeeds, and make polling continue to update logs and status without freezing the webview.

- [ ] **Step 6: Run lifecycle, formatting, and frontend verification**

Run: `cargo fmt --check --manifest-path src-tauri/Cargo.toml`
Run: `cargo test --manifest-path src-tauri/Cargo.toml`
Run: `npm run build`
Expected: formatting clean; all Rust tests pass; TypeScript/Vite build succeeds.

---

### Task 3: Bundle resources and restrict Windows release targets

**Files:**
- Modify: `src-tauri/tauri.conf.json`
- Modify: `.github/workflows/release.yml`
- Modify: `package.json` / `package-lock.json`
- Modify: `src-tauri/Cargo.toml` / `src-tauri/Cargo.lock`
- Modify: `scripts/make-updater-json.mjs` only if the existing Windows-only call needs adjustment
- Verify: built installer resource tree and updater manifest

**Interfaces:**
- Tauri resource paths preserve `server/runtime/python`, `server/runtime/node`, `server/node_modules`, and existing server sidecar files under the installed resource directory.
- CI must run runtime preparation and `npm ci` before `tauri build`.
- Keep Windows signing/updater secret handling unchanged.

- [ ] **Step 1: Configure Windows-only Tauri packaging**

Set bundle targets to `msi` and `nsis`; include the staged runtime directories and `server/node_modules`; configure `bundle.windows.webviewInstallMode.type` as `offlineInstaller`.

- [ ] **Step 2: Make release CI build Windows x64 only**

Keep the Windows runner and signing flow. Use Node `24.22.3` and Python `3.13.17` on the build runner, prepare runtimes, install frontend dependencies with `npm ci`, then build MSI/NSIS and generate the Windows updater manifest. Remove Linux dependency setup, build, artifacts, and Linux release manifest collection.

- [ ] **Step 3: Bump synchronized app metadata to 0.1.8**

Update package, lockfile root metadata, Tauri config, Cargo manifest, and Cargo lock package metadata together. Keep updater signing keys and existing release-tag equality checks unchanged; do not make or push a tag.

- [ ] **Step 4: Validate manifests and produced bundle contents**

Run: `npm run prepare:windows-runtime`
Run: `npm ci`
Run: `npm --prefix server ci`
Run: `npm run tauri build`
Expected: successful Windows build produces only `.msi` and `.exe`/NSIS installers, and the extracted resource tree contains the staged Python, Node, `jsdom`, and sidecar files. Inspect the installer config/build log to confirm WebView2 is embedded in offline mode.

---

### Task 4: Update user instructions and release notes

**Files:**
- Modify: `README.md`
- Modify: `CHANGELOG.md`
- Modify: `run.bat` if needed for the supported Windows developer setup

**Interfaces:**
- Public installation instructions advertise Windows MSI/NSIS only.
- Source-build instructions prepare staged Windows runtimes before Tauri bundling; production end users need no separate Python/Node/npm installs.
- Clarify that Duck.ai still needs an internet connection and that the offline WebView2 payload increases installer size by approximately 127 MB.

- [ ] **Step 1: Update the Persian and English installation/build sections**

Remove Linux installer/build instructions for the next release; document the Windows-only source preparation command and bundled runtime behavior. Preserve the existing API/client setup documentation.

- [ ] **Step 2: Add the 0.1.8 changelog entry**

Record the startup hang fix, bundled runtimes/dependencies, offline WebView2, and Windows-only release in Persian and English.

- [ ] **Step 3: Check docs and release-version alignment**

Run a targeted search for old Linux installer claims and version `0.1.7` in active release metadata. Expected: Linux-only historical changelog references remain historical; active README and release workflow describe Windows only; all active package versions equal `0.1.8`.

---

### Task 5: Final clean-start verification and user handoff

**Files:**
- Verify all changes above; no GitHub release files are published from this step.

- [ ] **Step 1: Run all available local checks**

Run the Rust formatting/tests, frontend build, runtime preparation, and full Windows Tauri build from Tasks 1–3. Record actual results and installer size; do not claim a test passed without its output.

- [ ] **Step 2: Verify the clean-runtime path**

Run the built app using its bundled Python and Node paths with no dependency installation. Confirm the API responds on `/health`, then exercise one chat and one image request if Duck.ai is reachable. Confirm start/restart/tray paths and UI failure behavior.

- [ ] **Step 3: Hand the installer to the user for an independent installation test**

Provide the generated Windows installer and ask the user to install it on their machine. Do not commit, tag, push, or create a GitHub release until the user reports success and explicitly approves publishing. The current working directory has no `.git`; perform any later Git operation only from the user's actual repository clone.
