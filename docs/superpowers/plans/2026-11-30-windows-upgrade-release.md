# Windows Upgrade Release Implementation Plan

> **For agentic workers:** Use superpowers:executing-plans to execute this plan in the current session. Steps use checkbox syntax for tracking.

**Goal:** Publish the local 0.1.8 changes with Windows installers that upgrade the existing installation.

**Architecture:** Preserve Tauri's existing installation identity and standard NSIS/MSI upgrade behavior. Restore Git history from the existing GitHub repository without overwriting source files, verify the local changes, and trigger the existing tag-based release workflow.

**Tech Stack:** Tauri 2, Rust, React, Node.js, embedded Python, GitHub Actions.

**Spec:** `docs/superpowers/specs/2026-11-30-unresponsive-startup-design.md`, including its release and upgrade follow-up.

## Global Constraints

- Version: `0.1.8`; tag: `v0.1.8`; repository: `MSNsoftware/DuckBridge`.
- Keep `DuckBridge`, `com.duckbridge.bridge`, and NSIS `currentUser` identity.
- Preserve x64 MSI upgrade code `fd33baa4-7b7d-516f-b33f-5ca6e0c295b5`.
- Preserve user settings and Git history; never force-push or install over the user's live app during verification.
- The user has explicitly authorized commit, push, and obtaining installers through GitHub.

## Review Focus

- Prior NSIS 0.1.7 installation: inspect generated installer upgrade detection and unchanged identity.
- Prior MSI installation: compare the pinned upgrade code with Tauri's original generated value.
- Existing settings: confirm settings remain in identifier-based app data, outside the installation directory.
- Missing system runtimes: run the packaged backend smoke check with Python and Node removed from PATH.
- Release failure or missing assets: inspect Actions results and confirm EXE/MSI and updater manifest refer to 0.1.8.

## Task 1: Prepare and verify the release

**Files:** `src-tauri/tauri.conf.json`, `README.md`, `CHANGELOG.md`, existing local source and release changes.

- [ ] Pin NSIS install mode and the existing MSI upgrade code.
- [ ] Complete Persian/English Windows installation, upgrade, and source-build instructions and 0.1.8 notes.
- [ ] Run `npm test`, `npm run build`, Rust formatting/tests, and the packaged runtime smoke check.
- [ ] Review the complete diff and staged file list; exclude generated runtimes, secrets, and local settings.
- [ ] Commit and push main, then push `v0.1.8` to trigger the release.
- [ ] Verify the GitHub build, installer upgrade metadata, and downloadable release assets.
