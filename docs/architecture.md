# Architecture

This repository contains orchestration, four Nextcloud patches, a Qt dependency
patch and verification tools. It does not mirror Nextcloud Desktop. A clean work directory owns all source,
dependency, installation and package output. Scripts reject reused source clones
so old build products cannot accidentally enter a fresh candidate.

## Data flow

1. [versions.json](../config/versions.json) fixes the official release/commit,
   vcpkg registry/tool, Qt version/recipe tree, libp11 source hash and WiX packages.
2. [fetch-upstream.ps1](../scripts/fetch-upstream.ps1) fetches the official tag,
   resolves annotated tags to commits, verifies the approved pin or expected
   candidate commit, checks source version and writes a per-build source lock.
3. [apply-patches.ps1](../scripts/apply-patches.ps1) hashes patches and applies
   the reviewed Nextcloud patches with `git apply --check`; there is no three-way repair.
4. [build-arm64.ps1](../scripts/build-arm64.ps1) selects a native ARM64 MSVC
   environment, requires trusted cached dependencies, builds icon tools and
   compiles GUI/client/shell/helper/test targets. The candidate uses `-Phase All`;
   a missing dependency ABI fails instead of starting a source build.
5. [run-build-stage.ps1](../scripts/run-build-stage.ps1) separates staging, upstream
   tests, packaging, verification and evidence generation. `All` invokes these
   stages sequentially in the compilation job, retaining every mandatory gate.
   Candidate builds neither create nor restore a workspace archive. The small
   compilation-identity JSON remains required by stage and evidence validation.
6. [package.ps1](../scripts/package.ps1) deploys runtime/QML/TLS resources and
   ARM64 CRTs, converts scratch copies of upstream WiX authoring, and builds MSI.
7. [verify-build.ps1](../scripts/verify-build.ps1) checks architecture/imports,
   MSI properties and Binary streams, cabinet hashes, installation, loader/startup
   and uninstallation on a disposable Windows host.
8. [make-evidence.py](../scripts/make-evidence.py) emits a dependency inventory,
   CycloneDX summary, supplier SPDX documents, per-file hashes, source bundle and
   unsigned provenance statement, then packages the verified output ZIP. A
   separate job attests that ZIP using GitHub's OIDC identity on successful
   protected-main builds. The compiler has no signing permission.

The ordinary build job has only `contents: read` and `actions: read`. Attestation has separate,
scoped OIDC/attestation permissions. Scheduled maintenance builds a candidate
before a separate writer job proposes its metadata. It cannot approve a version.

## Deliberate departures from upstream

- Source-based vcpkg recipes replace Craft because the reviewed Craft version
  initially lacked the necessary native bootstrap. A newer forked Craft PoC now
  works; switching would need additional fork review and replace the working cache.
  See [reassessment.md](reassessment.md).
  Qt remains 6.11.2, with overrides for every Qt module in its dependency closure.
  The current source registry fixes other transitive versions, including KDE
  6.32.0 and QtKeychain 0.18.0. This is a different dependency closure from Craft.
- The runner's serviced native MSVC compiler replaces an assumed VS2022 install;
  the current `windows-11-arm` label uses VS2026. Target architecture is checked.
- WiX 5 provides ARM64 helper libraries and custom actions; WiX 3 does not.
  Official authoring is converted at build time and retained in the work tree.
  The installer UI is English only; application translations remain deployed.
- A small source-built Qt SVG renderer and PNG-to-ICO wrapper replace a separate
  binary graphics toolchain. They consume upstream icons without modifying them.
- The updater is explicitly off. Crash reporting is explicitly off, matching
  upstream's unsupported ARM target policy. Sync, TLS, credential storage,
  Explorer and virtual-files code is not patched or disabled.

The MSI ProductName says “Unofficial ARM64”; registry/application identity and
upgrade codes remain upstream-compatible. The installer targets per-machine
installation. No automatic signing, certificate creation/import or trust changes
occur. Upgrade behavior must be validated before a real installation.

## Repetition and supply-chain boundaries

Runtime dependencies compile from hash-verified source recipes; vcpkg's tool
downloads and WiX's official signed packages remain explicit supplier-binary
dependencies. SHA checks do not prove source correspondence. Windows/compiler
images are serviced rather than immutable. MSI product GUIDs, timestamps, debug
paths and archive metadata vary. This is an auditable pinned-input build design,
not a demonstrated bit-for-bit reproducible build.

A separate default-branch dependency producer persists immutable per-ABI vcpkg
artifacts immediately. Client/candidate/PR artifacts are never accepted as cache
inputs. Base, SVG tool validation, QML and remaining dependency phases run on separate native runners;
a fresh warm job requires a complete cache. After reviewing and locking its
seals, a maintainer explicitly dispatches a separate client workflow run. Sharing a reusable client job inside the producer run
would defeat artifact-cache isolation and is prohibited.
The uncached source build remains available in the dependency producer and local
script, outside the required candidate path. Explicit archive probes and
attested historical checkpoint diagnostics remain in the diagnostic workflow;
their results are not prerequisites for a candidate. See
[build-performance.md](build-performance.md) for integrity, provenance, source
retention and the decision to retain patched source Qt.
