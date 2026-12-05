# Security review

Review date: 2026-12-04. This is a scoped source/build review, not a security
certification, binary audit, or proof that dependencies are free of vulnerabilities.
Public source and passing GitHub Actions runs are insufficient evidence of trust.

## Evidence and scope

Official stable source: `ff17eae15133515d7bf9031f47cc6be271b140ca` (35.0.5).
Comparisons use the exact merge bases in [research.md](research.md).
The full fork deltas were inspected, including workflows and packaging scripts.
Build changes and the explicitly reviewed two-line date-boundary correction are adopted; neither fork is a build input.
No fork binaries, keys or certificates were downloaded or executed.

The exact per-file inventory and diff hashes are recorded in
[source-evidence.json](source-evidence.json). Dudiebug's five-file delta is
limited to README, its Craft patcher and three workflows; its workflow references
additional missing build/test helpers. krotkeN's nineteen-file delta includes
the CMake/WiX files listed in the patch register, two CI workflows, a separate
MSI packager, update-XML generator, one Windows defaults batch file, datefield
application code, updater header/implementation and three test files. The updater changes remain excluded. Two date-boundary conversions are now adopted
after native diagnostic 47443332321 demonstrated a real UTC/local date defect;
see [reassessment.md](reassessment.md). Tests still use official assertions.

| Surface | Dudiebug delta | krotkeN delta | Decision / remaining risk |
| --- | --- | --- | --- |
| Sync, network, filesystem | Application source unchanged | Datefield UTC behavior changes | Retain sync/network/filesystem code; the documented date-only UTC correction changes GUI boundary conversion only. |
| Authentication, credentials | Unchanged | No credential-storage change in compared delta | Build official QtKeychain; do not enable token-only auth. Test Windows secure storage on a device. |
| TLS | OpenSSL target recipe change | Qt/OpenSSL deployment; updater redirect policy change | Keep official TLS validation, deploy TLS plugins; retain Qt HSTS fix. No certificate bypass. |
| Telemetry | No application delta | No custom app telemetry delta identified | No added telemetry; disable vcpkg/dotnet metrics. Existing upstream reporting is not audited end-to-end. |
| Updater | Existing updater retained | Custom GitHub feed; redirects and reply cancellation changes | Exclude fork updater and feed. Compile upstream updater OFF, visibly documented. |
| Dependency downloads | Mutable Craft/blueprints; binary caches/tool downloads | Unpinned pip, vcpkg fallback/master and source tags; tool downloads without fixed hashes | Pin registry, source commit/tag equality, Qt recipe tree, action SHAs, direct hashes. Source-build application runtime dependencies. |
| Architecture | Craft patches include windres machine-header rewrite | PE audits accept ARM64X; runtime uses official Qt binaries | Never relabel machine bytes. Require pure ARM64 for app/deps; narrowly allow Microsoft-signed CRT ARM64X only. |
| Installer / registry | Primarily Craft packaging | WiX conversion, native helper, registry/scope conversion | Reuse official authoring; audit MSI summary, File/Component/Binary tables and extracted payload. Installer remains elevated code. |
| CI | Scheduled dispatch and automatic releases | Defender exclusions; broad caches; release/signing/feed jobs | No Defender exclusions, no PR secrets, isolated trusted per-package cache producer; explicit separate publish gate. |
| Signing | No trust proof from artifact visibility | Self-signed certificate advertised | Produce unsigned MSI by default. Never import a root certificate or distribute a private key. |

Absence of suspicious lines in these deltas does not establish the safety of
their common upstream base, their dependency closure, their release runners or
their distributed installers. This review does not attribute malicious intent.

## Threat model and trust roots

Trust is placed in GitHub hosting/runner images, official Nextcloud source,
Microsoft's vcpkg registry/tool and compiler/SDK/CRT, Qt, KDE and other dependency
maintainers, and official WiX NuGet distribution. Git object identity detects
unexpected changes relative to reviewed pins; it does not authenticate authorship.
An attacker controlling a trusted maintainer, runner, registry or this repository
can still affect a build. Hashes downloaded from the same supplier establish
integrity relative to a recorded review, not independent authenticity.

vcpkg source archives use SHA-512 in pinned recipes. Build tools may be supplier
binaries fetched by vcpkg with recipe checksums. The vcpkg tool itself is downloaded
from Microsoft's official release with a recorded hash; its bootstrap script is
not remotely executed. Runtime binary caching accepts only artifacts from a
separate default-branch dependency producer, with GitHub digest verification;
client/candidate/PR artifacts cannot populate accepted entries. The reviewed dependency
exception is WiX 5.0.2's official signed NuGet packages, including ARM64 WcaUtil
and DUtil libraries plus Util custom-action binaries. Their nuspec files name
`wixtoolset/wix` commit `aa65968c419420d32e3e1b647aea0082f5ca5b78`; all five
packages include NuGet signatures and no package install scripts are executed.
The pipeline verifies signatures and fixed hashes before extracting or installing.
Neither source correspondence nor reproducibility of supplier binaries is proven.
An organization requiring an entirely source-built toolchain must independently
build and attest WiX and the Microsoft toolchain before using this pipeline.

## Pipeline controls

- Read-only build token, credentials not persisted in checkout; PR builds have no
  write token or secrets. No `pull_request_target` execution of submitted code.
- Scheduled maintenance separates source inspection/build (read-only) from the
  fixed-code PR writer. Upstream metadata is parsed as data and strict stable tags.
- Candidate updates do not change the approved configuration. Builds use the
  checked-in patch manifest; conflicts, missing patches and checksum failures stop.
- A dependency-only producer checkpoints completed packages before later failures.
  It never executes Nextcloud source, and no client job shares its workflow run.
  Cache readers validate a producer-only boundary, frozen legacy snapshots, workflow/run identity,
  namespace and artifact digests. See [cache trust review](build-performance.md).
  This relies on GitHub/trusted producer integrity; ABI hashes are not signatures.
- Artifacts include source/patch identity, dependency inventories, per-file hashes,
  SBOMs and local provenance. Hosted attestations are added where supported.
- No automatic release publication. The publication job requires a protected
  environment and an explicit workflow dispatch selecting a successful trusted
  build. Configure required human reviewers before enabling it.

The compiled application checkpoint is a separate, run-local debugging artifact,
never accepted by the dependency-cache reader. Its SHA-256 is bound to the compile
job output, not trusted solely from a checksum inside the same artifact. Validation
requires matching compilation-input/patch identity, paths, image, compiler and SDK.
A manual targeted diagnostic may reuse a completed manual default-branch build
only with an explicitly reviewed checkpoint SHA-256 and a successful compile job.
Packaging/verifier changes can reuse it; source/compiler/flag/dependency changes
alter the compilation fingerprint and are rejected. Original compilation identity
is retained separately from the current packaging workflow commit.
Failed tests remain failed even when installer steps run for diagnosis. Verified
bundles/attestations still require every required stage to succeed.

## Installer and update policy

Upstream's helper subtree requests a static CRT by replacing `/MD` in flag
strings. With modern CMake CMP0091, the runtime comes from the
[`MSVC_RUNTIME_LIBRARY` property](https://cmake.org/cmake/help/latest/prop_tgt/MSVC_RUNTIME_LIBRARY.html)
and the observed build flags contain no `/MD` string to replace. The third
Nextcloud build patch sets that property only for the helper subtree, preserving
upstream's static-runtime intent. The MSI binary audit additionally rejects
Visual C++ redistributable DLL imports: a serviced build runner already has those
DLLs, which could otherwise hide failure on a clean laptop before app-local CRT
files are installed. Diagnostic 47443332321 compiled the helper as AA64 with only Windows system
imports; the standalone-runtime check passed. Complete MSI verification remains
unperformed; this is not an installation test.

The upstream install directory, account/configuration identity, protocol and COM
registration are retained. The MSI display name explicitly says unofficial ARM64;
changing the application identity would break configuration/registry migration.
Upstream's upgrade code is retained so migration is possible, which also means an
explicitly run official x64 MSI may replace it. The build disables the updater at
compile time; registry policy alone is not sufficient protection. Manual updates
must verify architecture, hashes and provenance before installation. No updater
traffic is redirected to a fork. No feature is silently removed to pass a build.

Upstream scripts include elevated ACL and registry custom actions, legacy NSIS
uninstaller execution, and navigation-pane cleanup. Those are sensitive existing
behaviors. Native ARM64 helper compilation and MSI Binary-table architecture checks
are mandatory; shell integration cannot be validated just by inspecting filenames.
A disposable ARM64 VM install/uninstall test and a physical laptop test are required
before trusting a release with valuable data. Do not infer that CfApi needs a
self-signed root certificate from an unofficial README.

## Unresolved / release blockers

1. Native client compilation, the dependency graph and native Qt API gate passed.
   The corrected baseline passed all 104 upstream tests and generated an MSI.
   The Qt-version lookup correction passed native verification. A subsequent
   architecture check rejected an unused x64 compatibility CRT; packaging now omits
   only that exact Microsoft-signed, source-matching file if no PE references it.
   Architecture acceptance rules remained unchanged. Run 47455807293 passed
   all 181 payload and three installer-binary audits, cabinet comparisons, clean
   installation, installed CLI/GUI startup/IPC shutdown and uninstallation.
   This is CI evidence, not independent approval or physical-device validation.
2. Native CfApi, Explorer COM activation, DPAPI/credential storage, OAuth, upgrade
   migration and loss/recovery behavior need Windows ARM64 tests.
3. Unsigned packages can trigger SmartScreen and enterprise policy restrictions.
   Hashes and GitHub attestations do not replace Authenticode publisher identity.
4. Full dependency vulnerability and license compliance review remains necessary
   for each release; generated SBOMs are inventory, not vulnerability clearance.
5. Source-built Qt may exceed GitHub hosted disk/time limits; fail explicitly,
   then use an isolated larger native runner. Do not switch to unknown binaries.
6. Combined SBOM/source/provenance bundle assembly and attestation have not yet
   completed end-to-end. Keep releaseApproved false; finish independent review and
   configure required human release reviewers before any publication.

See [testing.md](testing.md) for release evidence requirements. No approval of
these residual risks is implied by the existence of this repository.
