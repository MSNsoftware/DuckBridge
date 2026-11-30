# Main integration and Windows release

**Goal:** Integrate the existing 0.1.9 performance changes into `main`, remove verified unused code, commit and push, and publish Windows installers with Persian and English release notes.

**Approach:** Preserve the existing Tauri/React/Python architecture and installer identity. Extend the existing release workflow to recognize a new manifest version on a push to `main`, retain tag/manual triggers, and skip already published versions. Build and test before publishing; create the version tag against the exact checked-out commit. Never move an existing tag.

**Release baseline:** The latest published release is `v0.1.7`; `v0.1.8` is tagged but unpublished. The `0.1.9` notes must describe both the Windows packaging/startup changes and the subsequent reliability fixes.

- [x] Verify the uncommitted streaming/image-cache changes; reproduce and fix the worker's shared-cooldown assignment before releasing the upstream slot.
- [x] Remove unused imports/helpers/assets and Python SDK packages without runtime consumers; ignore Python bytecode recursively.
- [x] Validate bilingual release notes before building, reject missing/mismatched versions, and configure MSI, EXE, updater metadata, signatures and SHA-256 checksums to publish only after tests succeed.
- [x] Run Node/Python/Rust tests, frontend build and isolated-runtime smoke test. Independent review is required before integration.
- [ ] Commit the feature branch, fast-forward `main`, push both branches, and verify the GitHub Actions result and release downloads.

## Local verification

- Node: 13 passing tests, including bilingual extraction, exact version matching, missing-translation rejection, polling and package configuration.
- Python: 18 passing tests using freshly prepared embedded Python 3.13.17 include image eviction, concurrent catalog refreshes, stream cancellation, upstream serialization and cooldown.
- Rust: 14 passing lifecycle tests; `cargo fmt --check` clean.
- `npm run build`, SHA-verified runtime preparation and relocation smoke test pass. The smoke test removes system Python/Node from PATH and exercises jsdom, `/health` and `/metrics`.
- `actionlint` passes; LF and CRLF packaging fixtures both pass, and a deliberately mismatched Cargo version is rejected.
- No live Duck.ai performance or installed-application upgrade claims are made by these synthetic checks.
- Independent review reproduced blocking `requests.Response.close()` on the event loop. Cancellation now signals urllib3's public `HTTPResponse.shutdown()` and leaves final close to the worker. On Windows both SHUT_RD and SHUT_RDWR probes left an active read waiting until timeout; the regression checks cancellation/health responsiveness and bounded worker cleanup separately. The upstream slot stays owned until the worker actually exits. This limitation is included in both release-note translations.
- Follow-up independent review accepted the public shutdown approach with the measured Windows contract. All 18 Python tests pass with cancellation/health under 0.5 seconds, eventual read-timeout cleanup, and serialization while a cancelled worker drains.
