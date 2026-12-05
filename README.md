# Nextcloud Desktop for native Windows ARM64

An **unofficial build-orchestration repository** for the official Nextcloud Desktop
client on Windows 11 Snapdragon/ARM64 devices. It fetches official source, applies
small build patches, compiles ARM64 dependencies and produces a native MSI with
audit evidence. Neither unofficial reference port supplies source or binaries to
the build.

**Status: a native ARM64 MSI passed hosted CI installation and startup checks.**
The application compiled natively, all **104 upstream tests passed**, and a
separate checkpoint-based run passed architecture/import audits, cabinet integrity,
installation, version/startup/IPC shutdown and uninstallation. Physical-device and
live-server sync validation and the independent security review remain outstanding.
No release has been published. See the [reassessment](docs/reassessment.md) and
[testing evidence](docs/testing.md).

The selected official stable release is **35.0.5**, commit
`ff17eae15133515d7bf9031f47cc6be271b140ca`, as checked on 2026-12-04. The official
Windows release index currently offers x64, with no ARM64 MSI observed. See
[research.md](docs/research.md) and [upstream issue 1677](https://github.com/nextcloud/desktop/issues/1677).

## Trust model

The repository minimizes divergence from official Nextcloud application logic.
Its three Nextcloud patches touch CMake/WiX build files only; a fourth patch retains
Nextcloud's Qt HSTS fix. Source/patch identity, Qt recipe tree, vcpkg registry,
source hashes and Action commit SHAs are pinned. Runtime dependencies build from
source, with ARM64 deployment checks. A separate trusted dependency workflow persists
completed vcpkg packages; candidate/client jobs only consume its verified artifacts.

Trust still includes the official maintainers, GitHub runner images, Microsoft's
compiler/SDK/CRT and vcpkg tools, Qt/KDE dependencies, and official WiX 5 signed
NuGet packages. WiX's native libraries and installer custom actions are explicitly
inspected and pinned supplier-binary inputs; their correspondence to source is not
independently established. Hashes, public source, signatures and passing CI do
not prove absence of malicious code. Read [security-review.md](docs/security-review.md)
before enabling distribution. Signing/reproducibility and full dependency security
review remain release responsibilities.

The built-in updater is **disabled using upstream's build option**, preventing
an x64 update from replacing this build. Updates require a reviewed ARM64 MSI.
No update URL is redirected, TLS checks are preserved, and no custom telemetry,
root certificates, private keys or secrets are bundled. The default installer is
unsigned and explicitly named “Unofficial ARM64”. There is no automatic release
publication or new-version promotion.

## Repository map

| Location | Responsibility |
| --- | --- |
| [.github/workflows](.github/workflows) | Native build, daily discovery, portable checks and approval-gated publication |
| [config/versions.json](config/versions.json) | Approved official commit and tool/dependency pins |
| [config/vcpkg.json](config/vcpkg.json) | Source dependency manifest, Qt 6.11.2 overrides |
| [patches](patches/README.md) | Ordered patches, hashes, rationale and provenance |
| [scripts](scripts) | Fetch, patch, compile, deploy, verify, collect evidence and maintenance |
| [tools/icon-tools](tools/icon-tools) | Source-built Qt SVG renderer and ICO wrapper |
| [tests](tests) | Portable security and maintenance regression tests |
| [docs](docs) | Research, review, architecture, testing and operations |

Why vcpkg and WiX 5 replace portions of Craft/WiX 3 is documented in
[architecture.md](docs/architecture.md). Upstream's complete source tree lives
only under the ignored work directory and in generated corresponding-source artifacts.

## Trigger a build

The [public repository](https://github.com/wicksense/nextcloud-desktop-arm64) uses
GitHub's standard `windows-11-arm` runner: currently 4 CPU / 16 GB RAM, with free
standard runner execution for public repositories. Actual runner assignment and
native compiler setup have succeeded. The label currently uses a VS2026 image;
the scripts check the actual native process and compiler target. No account or
signing secrets are required for a build. See the [visibility audit](docs/publication-audit.md).

Open **Actions → Native ARM64 build → Run workflow**. Leave `upstream_tag` empty
to build the approved commit. To test another official release, supply a strict
stable tag such as `v35.0.5`; that is a candidate and does not change the approved
lock. Daily maintenance also builds new stable candidates before proposing them.
PR changes affecting build code run native checks with read-only permissions.

For a new or expired dependency cache, first run **Native ARM64 dependency cache
and benchmark**. It persists each completed package, checks a fresh-runner restore,
then starts the client in a separate workflow. Normal client jobs require matching
cache entries and report missing packages instead of starting another long source
build. Select `source_only=true` for the explicit uncached fallback. The measured
initial 38-package dependency setup took about five minutes cached versus roughly
98 minutes cold. Client compilation then exposed a missing Qt session-management
feature. After correcting it, all dependency stages and the native Qt API check
passed; fresh-runner dependency setup took 3m41s including transfer and preflight.
Application compilation and installer tests are additional.
See [build-performance.md](docs/build-performance.md) for measurements and the
official Qt binary evaluation.

The Windows scripts can also run on a **disposable native ARM64 VM**, with native
PowerShell 7, Python 3, Git, CMake, Ninja, current .NET SDK and Visual Studio C++
ARM64 tools/Windows SDK already installed. Use a short path and sufficient free
disk space. The verifier installs/uninstalls the product; do not use a personal
machine with an existing Nextcloud installation for this automation.

```powershell
pwsh -NoProfile -File scripts/build-arm64.ps1 -WorkDir C:/nc-arm64-work
```

Use a new work directory for each attempt. A cold Qt source build can take hours
and may exceed hosted disk/time limits. Failures retain diagnostics and explicitly unverified candidates; they never
produce a verified bundle. No successful compilation is claimed until
the native job actually completes.

## Retrieve and verify the installer

The current CI-tested baseline is in
[successful installer-only run 47455807293](https://github.com/wicksense/nextcloud-desktop-arm64/actions/runs/47455807293).
Download its **upstream-test-diagnostics** artifact; the installer is
`output/Nextcloud-35.0.5-Unofficial-arm64.msi`, with verification JSON and logs beside
it. The 104-test report is in
[baseline run 47447450596](https://github.com/wicksense/nextcloud-desktop-arm64/actions/runs/47447450596).
These runs use the same compiled checkpoint; subsequent fixes changed packaging
and verification only. The installer is unsigned and has no release approval.

```powershell
gh run download 47455807293 --repo wicksense/nextcloud-desktop-arm64 `
  --name upstream-test-diagnostics --dir arm64-baseline
Get-FileHash ./arm64-baseline/output/Nextcloud-35.0.5-Unofficial-arm64.msi -Algorithm SHA256
```

Expected MSI SHA-256:
`954d433310ae315072dfe5814f63d70c011c9c74cef7a69859b2bc8670b5e7ff`.

The combined SBOM/source/provenance ZIP and attestation stage has not yet completed
end-to-end; do not infer it from the successful installer-only diagnostic. For a
future complete successful run, download **native-arm64-installer** from Actions.
It contains `verified-build.zip`. Ordinary workflow artifacts expire after 14 days.
Approved published releases retain prior versions and include that same ZIP.

If artifact attestations were enabled for a trusted default-branch build, verify
the ZIP before extraction (replace `OWNER/REPO` with the actual maintained repository):

```powershell
gh attestation verify ./verified-build.zip --repo OWNER/REPO
Expand-Archive ./verified-build.zip ./verified-build
Get-FileHash ./verified-build/Nextcloud-35.0.5-Unofficial-arm64.msi -Algorithm SHA256
```

Compare the MSI hash to its line in the extracted `SHA256SUMS.txt`. Verify the
repository identity, source commit, patch manifest, toolchain/dependency inventory
and verification results. The ZIP also contains a CycloneDX summary, dependency
SPDX SBOMs, per-image architecture/import audits, unsigned local provenance and
corresponding source inputs. A checksum fetched with a binary is not independent
authentication; an unsigned local provenance statement is not a cryptographic
attestation. GitHub attestation availability depends on repository/plan settings.

## Install, uninstall and update

Complete the disposable VM and physical-device checklist before using valuable
data. Quit the existing client and preserve its configuration and an independent
data backup. Install the reviewed MSI normally or with:

```powershell
msiexec /i ./Nextcloud-35.0.5-Unofficial-arm64.msi
```

Windows may warn about the unsigned publisher. This repository does not install
a certificate or instruct you to trust a self-signed root. Enterprise policies
may require a trusted Authenticode signing service before installation is possible.
Uninstall through **Settings → Apps → Installed apps**, or use `msiexec /x` with
the same MSI. Confirm shell cleanup and preservation of local data in testing.

The application/configuration identity and upstream upgrade code are retained
for compatibility. Migration from x64 and VFS journal preservation remain **untested**.
An explicitly launched official x64 MSI may still replace this build; updater
removal protects against automatic replacement, not a manually installed package.
Update by reviewing and installing a newly approved ARM64 MSI. There is no
automatic updater feed. Keep previous successful installers for recovery.

## Maintenance and release approval

The daily workflow ignores prereleases and special tags. It detects possible
official ARM64 support from official artifacts/source/discussion, builds a new
stable candidate with the existing patches, and opens a draft metadata PR with
results and logs. **It does not edit the approved version lock.** Existing candidate
PRs prevent repeated daily builds; failed patches/tests require human investigation.

Review candidate requirements, update approved tag/commit and dependency pins in
a separate reviewed change, rerun all tests, record device validation, and approve
the release policy. Publication requires a successful manual build of that exact
current default-branch commit, a verified ZIP attestation, and a protected `release`
environment reviewer who cannot self-approve. The initial release approval flag
is false. See [maintenance.md](docs/maintenance.md) for setup, promotion, patch
maintenance, source/license review and failure diagnostics. Repository visibility
does not approve installer publication: an independent security review and explicit
owner approval are still required before any release.

If official ARM64 support becomes available, verify the official signature and
feature parity, test account/configuration/VFS migration in a disposable VM, follow
upstream's installer instructions, then retire this build system. Retain historical
source, installer and validation evidence.

## Known limitations

- Native compilation, 104 upstream tests, MSI creation and hosted install/startup/
  uninstall checks passed. Isolated-server sync and physical-device tests have not
  run. CI smoke tests do not establish end-to-end validation of user-facing features.
- CfApi files-on-demand and Explorer integration are required build components;
  native COM activation, hydration and dehydration still require real-device tests.
- Built-in updates and crash reporting are explicitly off. Crash reporting is
  unsupported for ARM in upstream. Installer UI is English; app translations remain.
- Combined SBOM/source/provenance bundle assembly and attestation have not yet
  completed end-to-end. There is no claim of bit-for-bit reproducibility.
- Unsigned packages and supplier-binary trust remain distribution concerns.
  An SBOM inventories components; it does not clear vulnerabilities or licensing.

## Licensing and attribution

Orchestration helpers are GPL-2.0-or-later; see [LICENSE](LICENSE). Nextcloud
Desktop and its dependencies retain their original notices, license choices
and attribution. Qt dependency patches retain Qt licensing. The tested MSI includes dependency notices; its source inputs remain in the
compiled checkpoint referenced by the reassessment. The combined distribution
bundle is designed to include corresponding source and supplier inventories, but
that assembly stage remains unvalidated. Review complete source correspondence
and license obligations before publication.
Nextcloud is a trademark of its respective owner; this project is not an official
Nextcloud distribution. The two unofficial ports are acknowledged as technical
references in [research.md](docs/research.md) and the [patch register](patches/README.md).

## Build time and cache operations

Run **Native ARM64 dependency cache and benchmark** once to populate per-package
caches and automatically continue through warm verification and the client build.
Use `cold=true` for a measured cold graph; ordinary retries use `cold=false`.
Completed package uploads survive later build failures and timeouts for 30 days.
The client workflow also supports `source_only=true` for an uncached source build.
See [build-performance.md](docs/build-performance.md) for trust boundaries, timings,
resource diagnostics and the official Qt binary evaluation. Precompiled Qt 6.11.2
is currently blocked by the retained HSTS patch requirement. No releases are
automatically published by the dependency workflow.
