# Nextcloud Desktop for native Windows ARM64

An **unofficial build-orchestration repository** for the official Nextcloud Desktop
client on Windows 11 Snapdragon/ARM64 devices. It fetches official source, applies
small build patches, compiles ARM64 dependencies and produces a native MSI with
audit evidence. Neither unofficial reference port supplies source or binaries to
the build.

**Status: evaluation only; no installer is approved for production or public release.**
The native baseline compiled and its 104 upstream test executables passed (some
internal QTest functions skipped). Hosted installation/startup/uninstallation
checks passed. The [independent audit](docs/audit/independent-audit-9a5dad7.md)
identified provenance, retention, upgrade and security-update gaps. See the
[remediation record](docs/audit/remediation.md) for current evidence and open gates.
The [preserved candidate handoff](docs/audit/final-candidate-47613580097.md) records
run 47613580097 and its exact artifacts. The [independent re-review](docs/audit/independent-rereview-58ad69c.md)
found compiler-unwinding and historical encryption-format blockers; that candidate
is superseded pending [targeted fixes and a new build](docs/audit/n01-n02-remediation.md).
Physical-device and live-server validation have not been performed.

The selected official stable release is **35.0.5**, commit
`ff17eae15133515d7bf9031f47cc6be271b140ca`, as checked on 2026-12-04. The official
Windows release index currently offers x64, with no ARM64 MSI observed. See
[research.md](docs/research.md) and [upstream issue 1677](https://github.com/nextcloud/desktop/issues/1677).

## Trust model

The repository minimizes divergence from official Nextcloud application logic.
Three Nextcloud patches touch build files; a fourth makes the date picker use
consistent UTC boundaries, and a fifth corrects legacy encrypted-record parsing
with deterministic authentication/tamper regressions. Dependency patches retain
Nextcloud's Qt HSTS fix and
official Qt security backports; the source-build target is Qt 6.11.3. Source/patch identity, Qt recipe tree, vcpkg registry,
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
| [config/vcpkg.json](config/vcpkg.json) | Source dependency manifest, versioned Qt overrides |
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
PRs run portable checks. Native builds and targeted diagnostics are explicitly
triggered while the security remediation is being validated.

For a new or expired dependency cache, first run **Native ARM64 dependency cache
and benchmark**. It persists each completed package, checks a fresh-runner restore,
then seals successful stages on a separate runner. Review the immutable producer
run/commit/namespace in the dependency lock before explicitly starting the client. Normal client jobs require matching
cache entries and report missing packages instead of starting another long source
build. Uncached source builds remain available through the separate dependency
producer and the local script; the candidate workflow has no source fallback. The measured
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

## Installer approval and verification

No installer release is approved. Historical diagnostic artifacts are audit
material and are not recommended for installation. Installation instructions will
be published only after the candidate evidence and physical-device results are
reviewed and the owner explicitly approves publication.

Candidate verification and disposable-device procedures are maintained in
[testing.md](docs/testing.md). Verify provenance, the exact source commit,
dependency lock and all internal checksums; an attestation proves build identity,
not production approval. There is no automatic updater or release promotion.
The installer is unsigned; no certificate is installed or trusted automatically.

## Maintenance and release approval

The daily workflow ignores prereleases and special tags. It detects possible
official ARM64 support from official artifacts/source/discussion, builds a new
stable candidate with the existing patches, and opens a draft metadata PR with
results and logs. **It does not edit the approved version lock.** Existing candidate
PRs prevent repeated daily builds; failed patches/tests require human investigation.

Review candidate requirements, update approved tag/commit and dependency pins in
a separate reviewed change, rerun all tests, record device validation, and approve
the release policy. Publication identifies the exact successful manual candidate
run/attempt/commit and ZIP/MSI hashes in a later protected approval commit. It
requires main ancestry, verified attestation/evidence and a protected `release`
environment with mandatory manual owner approval. The sole maintainer may approve
their own dispatch; this does not constitute independent review. The release approval flag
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
and attribution. Historical source and verification evidence have been preserved
locally; see the [preservation record](docs/audit/baseline-preservation.json).
A candidate must contain complete corresponding source, notices and inventories
before approval. Expiring CI artifacts alone are insufficient for distribution.
Nextcloud is a trademark of its respective owner; this project is not an official
Nextcloud distribution. The two unofficial ports are acknowledged as technical
references in [research.md](docs/research.md) and the [patch register](patches/README.md).

## Build time and cache operations

Run **Native ARM64 dependency cache and benchmark** once to populate per-package
caches and continue through warm verification. Review and lock the resulting
seals before separately dispatching the client build.
Use `cold=true` for a measured cold graph; ordinary retries use `cold=false`.
New sealed dependency artifacts retain 90 days and survive later build failures
and timeouts. The candidate runs compilation, upstream tests, MSI packaging,
installer verification and evidence generation in one native job, followed by a
separate attestation job. Workspace checkpoint creation/restoration is not part
of that path; explicit archive diagnostics remain in the diagnostic workflow.
See [build-performance.md](docs/build-performance.md) for trust boundaries, timings,
resource diagnostics and the official Qt binary evaluation. Precompiled Qt 6.11.2
is currently blocked by the retained HSTS patch requirement. No releases are
automatically published by the dependency workflow.
