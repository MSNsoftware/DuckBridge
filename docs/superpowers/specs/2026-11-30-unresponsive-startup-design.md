# DuckBridge Windows self-contained installer — design

## Intent

Fix the installed Windows app becoming unresponsive during first launch and make the next Windows installer self-contained: an end user should not need to separately install Python, Python packages, Node.js, `jsdom`, or WebView2. Build and document Windows installers only for the next release. Do not publish changes before the user tests and approves them.

## Evidence and current behavior

- Windows Error Reporting recorded an `AppHangB1` for the installed `duckbridge-desktop.exe` version `0.1.7`.
- The Python 3.11 interpreter available on this machine does not currently have `fastapi` or `socks`, so the current fresh-start path needs dependency setup.
- On initial render, `src/App.tsx` automatically invokes `start_server` and silently discards its errors.
- `start_server` is a synchronous Tauri command. It calls `do_start`, which synchronously checks/installs Python packages and may run `npm install` with no timeout before spawning FastAPI. A synchronous Tauri command runs on the UI thread; this can explain the recorded application hang. The server state mutex is also held through this preflight.
- The app currently treats a spawned child as running without first confirming that the HTTP API is ready.
- The checked-in release workflow builds both Windows and Linux artifacts; the next release must produce Windows MSI/NSIS installers only.

## Approaches considered

1. **Install runtimes/dependencies on first run.** Keep the small installer and move the downloads/install process to a worker, but first-run readiness still depends on network access, package-index availability, and the local Python installation. Rejected because it does not meet the user's install-and-use requirement.
2. **Bundle Windows runtimes and dependencies in the installer (selected).** Build with an isolated CPython embeddable runtime and vendored locked Python dependencies, a bundled Node.js runtime and locked `jsdom`, and Tauri's offline WebView2 installer. This increases installer size and build work, but removes first-run Python/npm/WebView downloads and system-runtime requirements.

## Goals

- Keep the desktop window responsive during server startup and runtime checks.
- Ensure Python and Node runtime files plus their required modules are resolved from packaged resources in production, not from a developer's `PATH` or user-wide install.
- Surface startup errors instead of swallowing automatic-start failures.
- Distinguish starting, ready, stopped, and failed states; show ready only after `/health` responds.
- Build only Windows MSI/NSIS packages for the next release; remove Linux release jobs and stale Linux installer instructions.
- Preserve the API, settings, chat, image-generation, tray, and updater behavior.

## Non-goals

- Do not redesign the API/backend or change API authentication, proxy behavior, or supported models.
- Do not make Python, npm, or WebView2 downloads part of normal application startup.
- Do not create, tag, or publish a GitHub release until the user has tested the installer and explicitly approved publishing.
- The Duck.ai service itself still requires a working network connection; “offline installer” refers to app/runtime installation, not offline model access.

## Implementation decisions

- Target Windows x64 only for the next release. Stage the official CPython 3.13.17 embeddable distribution and Node.js 24.22.3 x64; install the pinned `server/requirements.txt` into Python at build time and install `server/package-lock.json` with `npm ci`.
- Configure Tauri to include the staged resources and WebView2 offline installer; limit bundle targets to MSI and NSIS.
- Resolve packaged runtimes from the installed sidecar resources. Keep system-Python/Node discovery available only for development builds if required by `run.bat`; never install dependencies at production startup.
- Run blocking start/restart/recovery work away from Tauri's UI thread, avoid holding shared lifecycle locks during long work, and record actionable startup stages/errors.
- Have the React startup flow report setup/start failures and consider the backend ready only after `/health` responds.
- Update release CI and user-facing installation/build documentation to Windows-only for the next release.
- Keep package, Tauri, and Cargo application versions aligned for the next version; do not create the release tag.
- Add focused checks for staged runtime contents, resource resolution, readiness, and Windows-only release targets; run available build/test checks before asking the user to test the installer.

## Acceptance criteria

- The Windows installer includes Python, all required Python packages, Node.js, `jsdom`, and the WebView2 offline installer; installed operation makes no pip/npm/runtime downloads.
- The next release is version `0.1.8`; embedded runtimes are CPython `3.13.17` and Node.js `24.22.3` x64.
- A clean Windows machine with neither system Python nor Node.js can launch the bundled backend after installing the app.
- A cold start leaves the UI responsive and communicates its starting state.
- If a packaged resource is missing or the backend fails to start, the UI displays a useful localized error and logs identify the failing stage/reason.
- If the backend starts, the app reports it as running only after `/health` succeeds.
- Existing stop/restart/tray behavior remains functional; verification results are reported accurately.
- The next release workflow produces only Windows MSI/NSIS artifacts and Windows-only install instructions.

## Release and upgrade follow-up — 2026-11-30

The user has now explicitly requested committing and pushing the local changes to
`MSNsoftware/DuckBridge` and obtaining the installers from a GitHub build. This
supersedes the earlier hold on commits, tags, pushes, and release publication.

Keep the existing `DuckBridge` product name, `com.duckbridge.bridge` identifier,
`duckbridge-desktop.exe` executable, and NSIS `currentUser` installation mode.
Pin the existing generated x64 MSI upgrade code
`fd33baa4-7b7d-516f-b33f-5ca6e0c295b5`. Use Tauri's standard installer upgrade
flow to replace the previous version and retain settings outside the installation
directory. A custom uninstaller is unnecessary and could remove user settings.
Recommend the EXE installer for the user's existing NSIS 0.1.7 installation;
existing MSI users should continue with MSI. Close the app from the tray before
upgrading. Verify tests and build preparation, push main and the `v0.1.8` tag,
then verify GitHub Actions and the downloadable release assets.
