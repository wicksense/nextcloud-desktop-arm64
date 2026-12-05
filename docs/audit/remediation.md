# Independent audit remediation

The complete [audit of 9a5dad7](independent-audit-9a5dad7.md) was read and checked
against the implementation, original checkpoint contents, GitHub job metadata and
Qt's current advisories on 2026-12-05. This is a working evidence register, not
production approval. No installer publication is authorized.

## Resume status — 2026-12-05

- The original working MSI, compiled checkpoint and validation evidence are
  preserved locally. All 24 newly compiled foundation packages from source run
  47534529753 are also preserved, with both artifact and package hashes checked.
- Targeted verification run 47540248522 stopped at the log parser, before native
  ABI verification: vcpkg prints selected features between the package name and
  triplet. The corrected parser checks exact name, features, version (including
  port revision), ARM64 triplet and positive completion. All 24 actual captured
  records pass locally; regression cases reject failed, altered or mismatched
  records. The local suite passes 43 tests and workflow lint passes.
- Local inspection of the preserved packages found 64 ARM64 PE images. Every
  code image has CFG. Two ICU data-only copies have no entry point, executable
  sections, imports, TLS callbacks or CLR metadata; CFG has no calls to protect.
  The verifier proves this structurally, with regression tests, rather than
  exempting names. ASLR, high-entropy ASLR and DEP remain mandatory for all images.
- Targeted verification [47542542734](https://github.com/wicksense/nextcloud-desktop-arm64/actions/runs/47542542734)
  **passed** on native Windows ARM64: all 24 packages installed from matching
  ABIs with source compilation forbidden, compiler fingerprints matched, 32
  runtime PE images passed architecture/import/mitigation checks, and native
  SHA-256, SQLite and compression probes passed. Loaded versions were OpenSSL
  3.5.10, SQLite 3.54.1 and zlib 1.4. vcpkg's cache-only install took 15.26 seconds.
  A separate Ubuntu job sealed the output manifest. Its artifact digest and
  Sigstore signature were independently verified locally against the exact
  workflow, full main ref, commit and run invocation. Evidence and bundle are
  preserved locally; immutable IDs/digests are in [baseline-preservation.json](baseline-preservation.json).
- [dependencies.lock.json](../../config/dependencies.lock.json) now selects that
  successful attestor, not the failed source run. This is a verified foundation
  subset, not a completed Qt dependency graph. The next targeted compilation
  stops after Qt Base and its separate seal, reusing those packages. Record its
  run ID here and hand off while compilation runs.
  Qt compilation, the new application/tests/MSI, full evidence assembly and
  physical-device validation remain outstanding. The historical MSI is still
  evaluation-only.

## Evidence preserved before expiration

The original artifact ZIP (2,097,617,543 bytes) and its inner compiled archive were
stream-hashed independently. Both match the historical GitHub digest and logged
checkpoint digest. The archive was inspected without executing its contents:
37,738 entries, installed vcpkg status and supplier SBOMs, source downloads,
recipes/overlays, patched Nextcloud source, compiled objects/tests, WiX inputs and
logs are present. The working MSI and hosted validation logs are also local.
See [baseline-preservation.json](baseline-preservation.json). These ignored local
files have no Actions expiry; an independent offline backup is still required.
Preservation does not retroactively attest the historical compilation.

A precise correction to F-03: the restore log contains **50 cache archives**,
including obsolete Qt ABIs. The installed status database contains **38 ports**:
12 from successful run 47423275878, 9 from 47393269373, 15 from 47394950947 and
2 from 47397920938. Headers/build tools are included in those counts. Thus 26
installed ports came from older failed runs, not 38 linked runtime packages.
GitHub confirms that 47397920938's base/QML/full compilation jobs succeeded and
only warm verification failed. This qualifies the impact; it does not supply
missing cryptographic provenance.

## Findings, decisions and verification

| Finding | Assessment and remediation | Supporting evidence / remaining gate |
| --- | --- | --- |
| F-01 GitHub enforcement | Valid for distribution; repo settings were independently confirmed empty. Add main PR/check/force-push/deletion protections, tag protections, SHA pin policy and a fail-closed release environment. | Public-repository rulesets/reviewers require admin access, which is available, and no paid upgrade. Independent human review and account 2FA cannot be supplied by build code. Settings changes and limitations recorded below. |
| F-02 real-device behaviour | Valid; upstream tests are meaningful but do not replace device/live-server tests. Retain full CTest output and enumerate QTest skips. | Historical 104 test executables passed; internal skips exist. Physical login, credential persistence, live sync, Explorer/VFS, interruption, uninstall and migration remain unperformed and block personal production approval. |
| F-03 failed-run exceptions | Valid provenance gap; cache-versus-installed count corrected above. Remove legacy snapshots, namespace exceptions and empty boundary marker. Verify actual successful individual compilation jobs plus signed output manifests. | No historical binary is silently promoted. Qt update and CFG flags require new ABIs; new stages must pass, be sealed and be selected by immutable run/commit lock. A later unrelated failure does not invalidate a successful sealed stage. |
| F-04 persistent poisoning | Valid threat; hashes alone cannot prove correspondence to source. Replace newest-wins selection with explicit producer locks and verify full-ref/source-commit/workflow/run attestations plus archive/package digests and compiler fingerprints. | Compilers receive no artifact/API/OIDC credentials. Separate Ubuntu sealing jobs have OIDC permission and execute no built code. Same-user processes on a compromised runner remain an inherent trust boundary; attestations do not prove a supplier/runner benign. Completed packages persist individually, with unsealed failed-stage output quarantined. |
| F-05 missing evidence/retention | Valid. Original evidence preserved locally. Public install/download recommendations removed. Candidate must carry complete source, SBOMs, notices and signed build identities. | Original MSI remains evaluation-only. New evidence assembly and offline verification must actually pass before claiming completion. Local preservation alone is not a durable public source offer. |
| F-06 Qt | Valid and incomplete: newer advisories exist. Move to 6.11.3 plus official post-release backports, retaining the HSTS fix; preserve non-Qt registry pins. | The exact Windows recipe sequence passes strict checks against checksum-verified source; redundant fixes are proven included by official Qt tag ancestry. Native compilation, full tests and installed runtime version still required. See security update analysis below. |
| F-07 tag called main | Valid latent bypass. Compare full refs; signed seals require refs/heads/main and exact source commit, and producer commits must be ancestors of main. | Regression covers refs/tags/main. Tag creation restriction and protected branch still required. |
| F-08 attestations vs approval | Valid documentation/consumer ambiguity. Attestation is build identity, never owner approval. Candidate status and source lock must be checked separately; publication stays disabled. | Strict signer workflow/full-ref/exact-source verification required. A successful candidate is not an approved release. |
| F-09 payload | Valid overbroad copying; static imports alone do not establish absence of dynamic use. Replace blanket DLL copying with deployment/import closure and explicit dynamic runtime components. | Keep upstream functionality, including TLS/PKCS#11, QML, translations and shader support. Record deliberate inclusions; validate installed startup and imports after trimming. |
| F-10 CFG | Valid hardening gap. Add /guard:cf to dependency triplet, libp11 and application/shell compiler/link flags. | Local inspection confirms CFG on all code images in the 24 foundation packages. Data-only applicability is proven structurally, never by filename. Native verification and the new full payload remain required; supplier custom actions are audited too. |
| F-11 installer identity/upgrade | Valid automatic replacement; ProductName already says Unofficial, but Manufacturer and shared UpgradeCode need correction. Use distinct MSI upgrade identity and prevent concurrent official installations. | Configuration identity may remain compatible, but migration requires explicit uninstall and device validation. No claim of x64/VFS migration safety; reverse installation behaviour must also be checked. |
| F-12 WiX replacements | Valid fail-open risk. Register transformations or assert exact match counts and inspect resulting MSI properties. | Architecture, scope, update policy, independent identity, upgrade rules and installer version must be checked. Remove or justify suppressed WiX warning. |
| F-13 candidate automation | Valid prediction, not observed failure. Deduplicate candidates using a durable branch before compiling; explicitly configure PR permissions. | No daily full retry loop. Daily discovery remains separate from promotion; candidate test failure stays visible. |
| F-14 README | Valid. Correct patch count/scope and test granularity, remove premature install advice and expiry-dependent source claim. | README now calls the historical build evaluation-only and links this register. |
| F-15 newest main after producer | Valid observation, not a demonstrated binary mismatch. Remove automatic full client build after a producer finishes. | Select immutable producer run/commit in the dependency lock; application provenance records both producer and orchestration identities. |
| F-16 paths | Confirmed informational. Runner paths disclose no private user data; installed Qt uses relative configuration. | No core change warranted; no reproducibility claim. |
| F-17 OpenSSL defaults | Confirmed informational. Admin-only locations are not an unprivileged injection path. | Record defaults and inspect actual provider deployment. Do not redirect trust stores or disable verification. Administrator-installed configuration remains part of the Windows trust model. |

## Qt security update decision

Qt 6.11.3 is the final 6.11 patch release. Staying in that series minimizes changes
to the working upstream 35.0.5 build and existing vcpkg recipe/features. Merely
changing 6.11.2 to 6.11.3 is insufficient. Qt publishes official 6.11 backports; only fixes absent from the selected release
are applied. Four dependency patches remain: HSTS, two HTTP response limit fixes,
and the VectorImage fix. Twenty downloaded backports are already present. Fifteen
Qt5Compat and four WebSockets patch commits were individually proven ancestors of
their official v6.11.3 tags. The SSPI fix matches the corrected release source and
passes a reverse patch check. Their provenance is retained in the security config.

The first local patch preflight was invalid: Git discovered the enclosing
orchestration repository and skipped paths. Native vcpkg correctly rejected the
redundant SSPI patch in run 47534529753, before compiling Qt. This was corrected
using `--git-dir=.git --work-tree=.` and by requiring actual checked paths, with no
skipped patches. The full Windows Qt Base recipe (26 patches) and Qt Declarative
recipe (one patch) then applied strictly. See [qt-patch-preflight.json](qt-patch-preflight.json).
The pipeline never suppresses a patch failure or applies fuzzy automatic repairs.

Sources checked:

- [Qt 6.11.3 release](https://www.qt.io/blog/qt-6.11.3-released) and
  [official 6.11 security patches](https://download.qt.io/official_releases/qt/6.11/).
- [Qt vulnerability list](https://wiki.qt.io/List_of_known_vulnerabilities_in_Qt_products):
  CVE-2026-95620, 96432, 105923, 107479, 107472, 107590, 101201, 105924,
  110944, 114366 and 82292 are fixed by the selected patch release. The list
  resolves the audit's uncertainty about 76151 and 105946: both were already
  fixed in 6.11.2. Individual upstream release sources take precedence over
  ambiguous aggregated version ranges.
- [HTTP response limits, CVE-2026-116337](https://www.qt.io/blog/security-issue-cve-2026-116337),
  [WebSocket handshakes, CVE-2026-114369](https://www.qt.io/blog/security-advisory-cve-2026-114369),
  [VectorImage, CVE-2026-123706](https://www.qt.io/blog/security-advisory-cve-2026-123706-qt)
  are applied where absent. The Qt5Compat XML/codec fixes are already in the selected official tag.
- [CVE-2026-105939 advisory](https://www.qt.io/blog/security-advisory-cve-2026-105939-qt)
  is already fixed in 6.11.3; the exact published fix commit is an ancestor of the release tag.
- [Brotli CVE-2026-111497](https://www.qt.io/blog/security-advisory-cve-2026-111497-qt)
  requires Brotli >=1.2.1; the locked system Brotli is already 1.2.1. This is a
  security-relevant reason to keep the coherent source dependency set.

Qt 6.12.1 is newer, but changing series and recipes would broaden compatibility
work without eliminating the need to triage current advisories. CVE-2026-15037
(XML comment/CDATA/PI serialization) is reported fixed only in 6.12.0 in the wiki;
does not apply to this client's DOM usage: the source parses PROPFIND responses and reads their fields; it does not create/serialize comment, CDATA or processing-instruction nodes from untrusted input. This is an applicability assessment, not a claim that Qt contains the fix. No claim that all dependencies have no vulnerabilities is
made. Other runtime dependency advisories must be checked against the actual SBOM.

## Next native checks and why they are targeted

The next run stops after Qt Base/foundation compilation and its seal. It tests
native CFG flags, official security patch application, compiler fingerprints,
per-package persistence and the separate-runner attestation path. It does not
compile the application or Qt Quick. After that succeeds, the remaining dependency
stages reuse those exact sealed packages. Only after cached dependency verification
passes will the application be compiled, tested and packaged. New Qt/CFG ABIs
require compilation once; packaging or evidence fixes will reuse signed compiled
checkpoints. There is no procedural requirement for another five-hour cold build.

## Repository settings implemented

GitHub confirmed these active controls on 2026-12-05:

- Main ruleset 28819201 requires PRs, the GitHub Actions `portable` check, signed
  commits, resolved review threads and an up-to-date base; force-push/deletion
  are blocked with no bypass actors. PR #1 was merged through this path and its
  squash commit bdf201c has a verified GitHub signature.
- Tag rulesets 28819204/28819205 prevent a `main` tag and prevent release-tag
  update/deletion.
- Actions are restricted to GitHub-owned actions, SHA pinning is required, and
  default tokens remain read-only. Candidate PR creation was deliberately enabled.
- The `release` environment has a required owner reviewer, self-review prevention,
  a main-branch-only deployment policy and administrator deployment bypass disabled.

No paid feature, signing key, new token or authentication change was introduced.
A one-maintainer PR can have zero independent approvals; it still needs checks
and a signed GitHub merge. The owner cannot approve their own release dispatch.
A second reviewer/actor is needed for a usable independent publication path.
Administrators can still edit repository settings; these controls cannot secure
an account against its own administrator. The API did not expose the account's
2FA status; the owner must verify that separately.

**Sole-maintainer practicality:** the current release gate is intentionally
closed and is **not operational for publication by wicksense alone**. GitHub's
API confirms that wicksense is the only required reviewer, self-review is blocked,
and administrators cannot bypass deployment review. A workflow dispatched by
wicksense therefore cannot receive its required approval. Publication needs a
second trusted actor with appropriate repository access and a documented review
arrangement; no paid feature is needed for this public repository. Candidate
artifacts and physical-device testing can proceed without publishing a release.
No protection has been relaxed to make the sole-maintainer path pass, and no
installer release is approved.

There is also a pending publication-policy constraint: the current publisher
requires the build commit to equal current main, while exact installer approval
is recorded in a subsequent commit. That prevents straightforward promotion of
an already-tested candidate. Resolve this against immutable candidate digests and
reviewed source identities before enabling publication; do not rebuild repeatedly
to try to match a preapproved hash or bypass an approval. This does not block
dependency verification, candidate artifacts or personal device testing.

## Individual package verification instead of failed-run exceptions

The generic completed-package verifier takes an explicit source producer as input,
requires a signed commit on main, a cold source run with zero inherited binaries,
immutable upload digests and a successful vcpkg compilation/cache-submission record
for each selected port. It rejects Qt and any package without that positive evidence.
It then installs those exact packages using the current pinned recipes/compiler
with source fallback forbidden, checks native architecture/CFG, and compiles/runs
small SHA-256, SQLite and zlib probes. Only a successful verification job can be
sealed, on a separate runner. The original source run and later failed Qt stage
remain explicitly recorded; the new attestation describes output verification.

This is a reusable policy, with no run ID or cutoff exception in its implementation.
It is intended to preserve the 24 finished foundation packages from 47534529753 without another source
compile. Its first attempt stopped at the feature-list parser; corrected native
verification and independent sealing passed in 47542542734. Authoritative job logs contain 24 positive completion records; PowerShell transcripts omit native stdout and are not sufficient for this check. Older pre-audit cache inputs
lack the required compiler/output records and signed producer and cannot enter this
path. Normal cache consumers require an explicitly locked successful attestor, its
Sigstore bundle, exact source ref/commit/run and every artifact/package digest;
vcpkg independently selects only the exact current package ABI. A lock may select
an earlier graph containing compatible foundation packages; this is not a wildcard
namespace or failed-run allowlist.

## Candidate evidence implementation awaiting native execution

Compiled checkpoints are retained for 90 days and have a separate signed manifest
binding the successful compilation job, upstream pin, compilation inputs,
compiler binaries, dependency evidence and archive/artifact digests. Packaging
changes can reuse them after full-ref/signature/digest checks, without a manually
supplied checksum. The source bundle includes the tracked orchestration, patched
Nextcloud tree, original recipe/overlay inputs, source archives and exact WiX source.
The inventory maps every deployed PE by hash to an input and inventories every
payload file, supplier SBOMs and Qt's own embedded-component SBOMs. The official
pinned CycloneDX schema is checked offline using PowerShell; an independent local
JSON Schema implementation also validated the bundled schema. Missing source
archives or runtime owners fail evidence generation.

Installer policy now uses an unofficial manufacturer, distinct upgrade identity,
separate install directory/product registry key and a detect-only guard against
official/legacy clients. The official NSIS uninstall action is removed. App account
configuration, URL scheme and shell COM identities remain upstream's, so concurrent
installation is unsupported. An official MSI cannot be made aware of this fork:
explicitly uninstall either client before switching in either direction. No device
migration has been validated. Whole-payload copying is replaced by Qt deployment,
import closure and documented dynamic crypto libraries. Qt debugging/designer
plugins and unreferenced test/host libraries are excluded; the offscreen test
backend and Microsoft shader support are deliberate inclusions.
