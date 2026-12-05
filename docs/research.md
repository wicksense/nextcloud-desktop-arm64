# Research: Windows ARM64 Nextcloud Desktop

Research date: 2026-12-04. Findings refer to the immutable revisions below,
not to later changes on the linked repositories. No unofficial executable was run.

## Official status and selected release

The official GitHub `releases/latest` API returned **v35.0.5**, published
2026-11-30, non-draft and non-prerelease. Its resolved commit is
`ff17eae15133515d7bf9031f47cc6be271b140ca`. GitHub hosts no assets on that
release; the official Windows download index lists
`Nextcloud-35.0.5-x64.msi` and its detached signature, with no ARM64 package.
[Issue 1677](https://github.com/nextcloud/desktop/issues/1677) remains open.
That combination and the source restrictions below establish that this selected
release does not supply an official native Windows ARM64 installer. An open
issue or a matching filename alone would not establish support.

Sources:

- [Official release](https://github.com/nextcloud/desktop/releases/tag/v35.0.5)
- [Official Windows downloads](https://download.nextcloud.com/desktop/releases/Windows/)
- [Official Windows CI](https://github.com/nextcloud/desktop/blob/ff17eae15133515d7bf9031f47cc6be271b140ca/.github/workflows/windows-build-and-test.yml)
- [Official Craft configuration](https://github.com/nextcloud/desktop/blob/ff17eae15133515d7bf9031f47cc6be271b140ca/craftmaster.ini)

## Official build process

The Windows CI uses `windows-2022`, Python 3.12, CraftMaster, and the
`windows-msvc2022_64-cl` ABI. Craft drives CMake/Ninja and MSVC. The selected
release pins Nextcloud Craft to `6e684481b778f177944642f588e6e6f3ed95f558`,
Qt to **6.11.2**, and brotli to 1.1.1, but names mutable `stable-35.0` branches
for its two blueprint repositories. The cache is hosted by Nextcloud. The
published x64 cache is not suitable for ARM64. Qt WebEngine is off in upstream's
Craft configuration; Qt Quick, Network, Widgets, SVG, WebSockets, Core5Compat,
QtKeychain, KDSingleApplication, OpenSSL, SQLite, zlib, libp11 and KArchive are
relevant dependencies. Tests additionally use Qt HttpServer/QuickTest and CMocka.

The `admin/win` tree produces a native MSI custom-action DLL, legacy migration
tools and WiX v3 authoring. The installed `msi/make-msi.bat` harvests a flattened
application tree with heat, compiles it with candle, links with light, and can
embed language transforms. Core installer behavior includes shell COM registration,
protocol handlers, shortcuts, ACL handling, old installer migration and registry
cleanup. Runtime deployment needs QML modules, platform/image/TLS plugins,
translations, ARM64 CRTs, sync libraries and both Explorer integration mechanisms.
Compiling only `nextcloud.exe` is insufficient.

Specific ARM64 blockers in the selected release:

- MSI target and WiX helper library lookup infer x64 from an eight-byte pointer.
- WiX v3 SDK used upstream lacks the required ARM64 native helper libraries.
- CfApi tools are chosen from target pointer size instead of host architecture.
- Craft's MSVC environment map omits ARM64. Some dependency recipes assume x86
  or x64 (notably Perl and OpenSSL). These are independent of application logic.
- Crash reporter ARM detection is case sensitive; ARM crash reporting is already
  unsupported upstream. This build explicitly records it as disabled.

## Unofficial repositories: exact comparison scope

Both repositories were cloned with their history and their full deltas reviewed.
The base was established with `git merge-base` against official history, not
inferred from a README or an installer filename.

| Repository/default branch | Reviewed head | Official merge base | Base version |
| --- | --- | --- | --- |
| Dudiebug/nextclouddesktoparm, master | `ebeb1af4a0139e3e8f1f401cc740e2b89a747553` | `8cda11a8b749a8d2e59f7cd7e784bc8f51353419` | 33.0.50 / 33.1.0 alpha |
| krotkeN/desktop, arm64-windows | `4935933af4758e94ff79994729aecf932b57ee95` | `a7e0262fafeb26225f2e8f74dfe0a4f21486db3b` | 35.0.50 / 35.1.0 alpha |

Neither default head is simply a fork of the stable 35.0.5 tag. Their release
workflows can fetch a different tag, so the default-branch base does not prove
the provenance of any downloadable binary.

Dudiebug's delta is five files: README, a Python Craft patcher, and three workflows.
There are no application source changes relative to that base. The patcher adds
compiler architecture mappings, fixes a zlib source URL and Git installation
layout lookup, adjusts Perl, selects OpenSSL's ARM target, modifies old liblzma
MSBuild configurations, rewrites a windres-generated object's machine marker,
and adjusts libffi/Python. The last two expand the dependency build substantially.
The machine-marker rewrite is excluded: changing metadata is not proof of valid
ARM64 code generation. Old liblzma adaptations are also obsolete for current
official Craft, which uses CMake and xz 5.8.4. The workflows track mutable
branches and can publish releases automatically.

The reviewed Dudiebug head also calls files absent from its tree, including
`patch_arm64_resources.py`, `patch-nsis-and-blueprint.py`,
`patch-kde-blueprints-arm64.py`, `arm64_config.py`, and a script regression-test
directory. Its current workflow is not self-contained. Successful historical
releases cannot establish that this reviewed head builds as written.
There is also an argument mismatch: its Craft patcher reads nine positional file
paths, including zlib, while the workflow supplies eight and omits zlib. That would
fail before patching rather than establish a working ARM64 build from this head.

krotkeN's delta is nineteen files: two workflows, CMake target/SDK fixes,
WiX ARM64 authoring and WiX 5 packaging, updater-feed generation, updater
redirect/lifetime changes, date conversion changes and tests. Its CI downloads
official Qt ARM64 binaries using unpinned pip/aqt, uses a runner-dependent vcpkg
baseline, builds some dependencies from tags, disables three KArchive compression
backends, adds Defender exclusions, and downloads tools without pinned checksums.
It supports publication and a fork-hosted updater feed, and describes self-signed
release certificates. These choices are not adopted here. Its reported 105 passing
tests and device tests in issue 1677 are third-party claims, not our validation.

## Chosen approach and core-logic conclusion

A lightweight orchestration repository can preserve the sync, authentication,
credential, TLS and filesystem application code unchanged. Small patches to
official build/installer files and a Qt dependency security fix suffice as the
intended build path; the complete native client compilation subsequently passed. A date-only
correctness patch is additionally needed to resolve a demonstrated upstream test
failure; it is not an ARM64 code-generation workaround.
Fork updater changes remain excluded. A later diagnostic proved an upstream
date-boundary defect; its two-line UTC correction is explicitly reviewed in
[reassessment.md](reassessment.md). This is the sole application behavior patch.
`BUILD_UPDATER=OFF` uses an existing upstream option and prevents installation
of the official x64 update. Updates are manually approved MSI installations.

Use source-built Qt **6.11.2** and dependencies via a commit-pinned Microsoft
vcpkg registry, retaining upstream's Qt HSTS expired-policy use-after-erase fix
as an explicit dependency patch. Keep KArchive's compression backends enabled.
Use official libp11 source with the hash from Nextcloud's blueprint. The reason
for departing from Craft is concrete: its Windows ARM64 bootstrap and several
transitive recipes need broad changes, including workarounds rejected above.
vcpkg already supports ARM64 source builds and hashes source archives. A pinned
Qt recipe tree/overrides preserve the upstream Qt version. Other exact dependency
versions are recorded by the registry baseline and generated dependency inventory;
they are not claimed to match Craft's complete closure.

WiX 5.0.2 replaces v3 for ARM64 native SDK support, retaining and converting
upstream's installer authoring in a scratch directory. Its official NuGet packages
are explicit binary trust dependencies, pinned by SHA-256 and verified with
`dotnet nuget verify --all` before use. This does not prove their correspondence
to source; see the security review. No port's precompiled assets are consumed.

## Runner verification

GitHub's current [hosted runner documentation](https://docs.github.com/en/actions/reference/runners/github-hosted-runners)
lists `windows-11-arm`, native ARM64, 4 CPUs, 16 GB RAM. Public repository
availability differs from private-repository larger-runner billing/entitlements.
The current label links to the
[VS2026 ARM64 image inventory](https://github.com/actions/runner-images/blob/main/images/windows/Windows11-VS2026-Arm64-Readme.md),
initially observed as image 20261123.225.2. The working baseline subsequently
used 20261127.230.1 with native ARM64 MSVC 14.52.37025 and Windows SDK 10.0.26100.0.
Both include ARM64 MSVC, CMake, Ninja and Python.
The older partner-runner inventory (20260105.41.1, VS2022) is stale and should
not be used to assume the current compiler. The workflow probes the live image,
requires a native ARM64 process and compiler target, and records actual tool
versions. Runner images and compiler servicing updates are not immutable pins.
Do not claim bit-for-bit reproducibility.

## Execution limits

The local host is Linux x64, with no Windows SDK/MSVC and initially no PowerShell.
GitHub CLI authentication was subsequently verified through the VM's existing
account. The repository is now hosted publicly after the [visibility audit](publication-audit.md),
and actual native Windows ARM64 CI builds completed. Native application
compilation, all 104 upstream tests, MSI creation and hosted install/startup/IPC
shutdown/uninstall checks passed; see [reassessment.md](reassessment.md). Physical-device tests remain
separate from hosted CI.
