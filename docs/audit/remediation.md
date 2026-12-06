# Independent audit remediation

The complete [audit of 9a5dad7](independent-audit-9a5dad7.md) was read and checked
against the implementation, original checkpoint contents, GitHub job metadata and
Qt's current advisories on 2026-12-05. This is a working evidence register, not
production approval. No installer publication is authorized.

## Re-review: N-01 / N-02 production blockers, 2026-12-06

[Targeted run 47667251704](https://github.com/wicksense/nextcloud-desktop-arm64/actions/runs/47667251704)
succeeded on native Windows ARM64 from signed source
`fc8185576942574f4354c73d0653cc74ede7baf7`. The complete 1,100,776-byte QtTest
log confirms **67 passed, 0 failed, 0 skipped, 0 blacklisted**, no expected failures
or unexpected passes, exit 0, in 1,544 ms. Every original row (13), all 53 parser/
historical regression rows and the synthetic diagnostic passed. The eight KDF
rows execute all 64 layout combinations and their wrong-passphrase/salt and
ciphertext/IV/tag tampering checks. The synthetic source matches the corrected
patch exactly apart from the one existing diagnostic slot.

Diagnostic artifact **15995622028** (538,484 bytes), SHA-256
`d67fe95543da3f860b8b8270f30d73ff3507fb54a1b7d3c8e5108d9b88193ed3`,
expires 2027-03-06T15:29:48Z and is preserved locally with the complete job log.
The [verification receipt](encryption-native-47667251704.json) lists every passed
row and hashes all retained evidence. All 39 packages / 79 source archives were
restored; six statements and Sigstore bundles are byte-identical to the previously
independently verified seals. Generated command replay (610 commands / 117 links),
native unwinding and independent re-audit of three probe images plus the static
MSI helper pass. This diagnostic artifact is not a final attested installer.

Complete All candidate [47663461284](https://github.com/wicksense/nextcloud-desktop-arm64/actions/runs/47663461284)
passed generated compiler/resource/linker verification, then failed compiling the
new historical-KDF tests. The two historical derivation helpers are defined only
in the implementation file, absent from the public header and not exported from
the Windows DLL. The current helper is declared but also not exported. The
corrected test uses the existing public OpenSSL PBKDF2 API with upstream's exact
three parameter sets, checks success and all key lengths, and does not expose
internal helpers. Production source/header bytes, every prior test row and all
prior assertions are unchanged. [The correction receipt](kdf-test-linkage-47663461284.json)
records the retained diagnostics, source/patch hashes and validation evidence.

All **94** portable tests, PowerShell regressions, strict actual patch application
and actionlint pass. A local Linux C++ public-OpenSSL probe compiles, links and
matches 24 derived keys against independent Python hashlib; this is not native
QtTest execution. The actual failed-run database now retained in diagnostics also
passes local replay: **610 compilation commands / 117 links**, including separate
resource identities. All 39 dependency packages remain pinned and reusable under
namespace `102b94f44d3aa4dbbd1d06fd`; none were rebuilt.

**Targeted gate passed.** Proceed with the existing complete All candidate using
the same 39 packages, compiler settings and application patch. Required remaining
results: full application and 104 upstream suites, verified MSI, combined SBOM,
source/licensing bundle, checksums/provenance and separate final attestation.
Independent security re-review and physical-device testing remain necessary before
production approval. No implementation, dependency or build architecture change.

[Targeted run 47659284577](https://github.com/wicksense/nextcloud-desktop-arm64/actions/runs/47659284577)
restored all **39** verified packages and passed the native EXE/DLL/module
exception-unwinding test and PE exception/CFG audit. It then stopped before
application compilation or encryption tests because the verifier incorrectly
classified `nextcloud_csync_version.rc` as an unexpected language. Diagnostic
artifact **15992226310**, SHA-256
`01d30ac898c6d2e2ca6b5498886222bd4c834642950577e996bdb16ae64bb30a`,
is preserved with the complete job log. The three downloaded probe binaries were
independently re-audited locally and pass the unchanged PE policy.

The narrow [RC verifier correction](../../scripts/compiler_configuration.py)
recognizes direct SDK RC and CMake `cmcldeps RC` commands, matches the configured
resource executable and hashes it against the existing verified toolchain identity.
Resource commands are recorded separately and cannot satisfy C/C++ target coverage.
All C/C++ flags, static CRT, linker and PE checks remain mandatory; unexpected
languages remain rejected. Exact database/cache/Ninja inputs are now copied into
the existing logs before verification, including on failure.

**94 portable tests**, PowerShell regressions and actionlint pass. The complete
retained baseline graph was expanded with official pinned Ninja: **593 C++, 3 C
and 14 RC** commands and **117 links** pass after adding only the intended CFG
fragments, using the failed-run cache. This is a baseline replay, not the missing
failed-run database: the old artifact did not retain that database or raw Ninja
commands. All 14 resources use the recognized SDK wrapper; C commands belong to
test targets, and nine required application/shell/helper targets retain their
complete option checks. No other incompatible language or command form was found.
The [receipt](rc-verifier-47659284577.json) binds inputs, counts and evidence hashes.

The existing complete **All** candidate job remains the final path after targeted
encryption validation succeeds. It must pass the native probe, full application
command checks, all upstream tests including encryption, MSI verification and
complete evidence generation before separate attestation. Replacement installer
validation remains outstanding.

The complete [independent re-review](independent-rereview-58ad69c.md) was read and
both findings independently reproduced. [The current remediation handoff](n01-n02-remediation.md)
records the exact fixes, original/new flag comparisons, authentic iOS source,
94 portable tests, 15,350 local format/AEAD checks, supported TUF verification and
the partial targeted native results above. **47613580097 is superseded as the proposed
production candidate; preserve it unchanged as comparison evidence.** Neither
installer is approved for production. Re-review and physical-device tests must
use the replacement MSI's digest after the next complete build succeeds.

The 39 attested dependencies remain pinned and intact. No dependency, workflow
architecture or cryptographic algorithm changed. Native compiler unwinding has
passed; encryption and complete All compilation,
104 upstream suites, MSI isolation, SBOM/source/provenance and final attestation
remain outstanding. The [runtime advisory assessment](runtime-advisories-20261206.md)
records newly disclosed liblzma issues and their current applicability; they are
not silently marked fixed. Publication remains blocked by both approval flags.
Distribution-only licensing, trademark and immutable-release work is deferred.

This section supersedes older frozen/ready-for-device wording below. Historical
104/104 results describe the old bytes, not validation of the current changes.
Two of its 18 QTest skips were caused by repository PATH filtering of checksum
tools; the original skip sites were upstream, but their cause was not solely
upstream platform behavior. No skips or failures are newly waived.

## Frozen candidate 47613580097 — verified handoff, 2026-12-06

**Implementation is frozen at `58ad69c7e4fdbf6aca0075c1b596b1135c36c3f8`.**
[Run 47613580097](https://github.com/wicksense/nextcloud-desktop-arm64/actions/runs/47613580097),
attempt 1, passed the native All job and separate final attestation **77017565**.
The complete installer artifact **15973074440** and diagnostics **15973731530**
are downloaded and preserved with their API digests. Strict online and saved-bundle
Sigstore verification binds the final ZIP to the exact source commit, full main
ref, signer workflow, GitHub-hosted runner and run attempt. All six dependency
seals passed independent offline verification; all 39 preserved package and 79
source-archive outer/inner hashes match. No dependency was rebuilt.

The [final reviewer/device handoff](final-candidate-47613580097.md) and
[machine-readable receipt](candidate-47613580097.json) record exact artifact IDs,
SHA-256s, verification commands, source/licensing inventory and remaining risks.
The MSI for device evaluation is **59,183,796 bytes**, SHA-256
`ca3ca17e5d5efd5aec9c200520c1066229b4b86af08c5f2147dd0aa67fc69db8`;
the attested ZIP hash is
`f529ac9346f305ed6738e6ceb351bd222b9a8cf4b3d05bf3a53c1aca819f3281`.

All 104 CTest executables passed in 532.96 seconds. The complete diagnostic raw
log records 102 QtTest totals: 1,623 passed / 0 failed / 18 skipped / 0 blacklisted,
plus 34 existing upstream expected-failure records; CMocka adds 10 passing tests.
ClientSideEncryptionTest passed all 13 original and 44 additional rows (57 total),
without skips or expected failures. Two JUnit outputs still exceed the 10 MiB cap;
the complete preserved LastTest.log supplies their missing totals and all outcomes.
No test was disabled or newly waived. MSI/runtime/isolation/translation checks,
combined SBOM/schema/ownership, all 6,944 regular source-file hashes and 135
provenance subjects passed. Independent MSI extraction matches all 1,653 payload
files and all 122 payload plus three embedded ARM64/mitigation audits.

Independent re-review and physical-device/live-server testing remain **open**.
The unsigned candidate is not approved for personal production or public release.
GitHub artifacts expire 2027-03-06; local preservation is not a permanent public
source offer or independent backup. Both release approval flags remain false.
No implementation change, build dispatch or publication was made for this handoff.
The current disposition table below supersedes earlier pending-stage statements;
older sections retain the dated investigation history.

## Candidate 47608512457 — translation deployment and MODULE hardening

[Run 47608512457](https://github.com/wicksense/nextcloud-desktop-arm64/actions/runs/47608512457)
restored the 39 packages, compiled and passed 104/104 suites, then generated an MSI
and failed verification on missing `translations/qtbase_de.qm`. Both retained
artifacts are downloaded, hash-verified and preserved locally. This MSI remains
unverified; installation/evidence/attestation did not run.

[Full packaging review](packaging-47608512457.md) and the
[complete catalog comparison](translation-inventory-47608512457.json) confirm that
Qt translations 6.11.3 are already in the sealed cache. Official windeployqt emits
33 merged catalogs, but leaves raw Base filenames out. Explicitly deploy all 33
Base catalogs from the existing verified package, retain all 33 merged catalogs
and strengthen verification with per-locale coverage, source-byte hashes and a
deployment receipt. The original German-file check remains mandatory. No package
is rebuilt or added; all dependency identities and namespace remain unchanged.

The review also found CFG absent on three application MODULE shell DLLs and the
embedded MODULE MSI helper. The application CMake arguments omitted the MODULE
linker flag family. Add the missing `/guard:cf` linker flag; keep all mitigation
checks unchanged. No application logic or source patch changes. The existing
native environment probe gains a tiny isolated MODULE smoke fixture using the
actual application compiler/linker arguments and production PE auditor; it does
not compile Nextcloud or any dependency. All 75 portable tests, actual deployment/verification
of the retained catalogs, eight negative translation cases, existing PowerShell
security checks and actionlint pass locally.

Native [probe 47613239766](https://github.com/wicksense/nextcloud-desktop-arm64/actions/runs/47613239766)
passed: actual MODULE flag, native AA64/CFG/ASLR/DEP/import audit, all 75 tests and
eight translation rejection cases on Windows ARM64, and prior repeated-stage
identity/environment checks. The hash-verified artifact, PE report and complete
job log are preserved and indexed in the preservation register. The 33 real Base
catalogs plus 33 actual merged MSI catalogs also passed the production deployer
and verifier locally without changing merged bytes. The complete candidate can
now retry the existing All phase with the unchanged 39-package sealed cache and
separate final attestation. Actual shell/helper CFG, MSI install/isolation and
combined evidence remain mandatory and are not yet claimed successful. Dispatch
ID/status are recorded in the session/local handoff.

VBScript deprecation is documented separately in the review. It did not prevent
MSI creation; installation with/without that engine is not yet validated. No
unrelated installer change or automatic engine installation is introduced. All
MSI isolation, SBOM/source/licensing/checksum/provenance and separate final
attestation gates remain mandatory. Publication remains disabled.

## Candidate 47594434018 — environment and fixture-path corrections validated

[Complete candidate 47594434018](https://github.com/wicksense/nextcloud-desktop-arm64/actions/runs/47594434018)
compiled natively using the 39 attested packages and passed **104/104 CTest suites**
(JUnit: failures 0, disabled 0, skipped 0). Packaging then failed before its first
payload operation: `vcvarsall arm64 failed: The input line is too long.` The
hash-verified complete diagnostic ZIP is retained locally at
`.work/research/app-47594434018-diagnostics.zip`, artifact `15964979481`, SHA-256
`4d59fe7ad62e9b804aceacceec4676148ddb4de6e193e56320b553722a95a9dc`.
This is a build-environment failure; the parser correction passed the full suite.
No MSI or final candidate attestation was produced by that run.

The previous All loop re-entered `vcvarsall` at every stage and repeatedly
prepended dependency/test paths in the same PowerShell process. The Package
entry was its fourth initialization. Native probe
[47607532512](https://github.com/wicksense/nextcloud-desktop-arm64/actions/runs/47607532512)
confirmed the growth: after initializations 1/2/3, PATH lengths were
4,053 / 5,893 / 7,733; INCLUDE 663 / 1,327 / 1,991; LIB 386 / 773 / 1,160;
LIBPATH 471 / 943 / 1,415 characters. Initialization four reproduced the command
line limit. Only lengths/counts were recorded; environment values/secrets were
never logged. Its hash-verified artifact `15969083862` is preserved locally at
`.work/research/environment-probe-47607532512.zip`, SHA-256
`e49bf223555b092f9f51700e15e5fb2ab28ba12d54be50330a9497ff625337c0`.

The minimal correction retains the shared dependency compiler initializer
byte-for-byte, preserving cache namespace `102b94f44d3aa4dbbd1d06fd`. All invokes
it once; stage calls explicitly reuse that environment, enforce native ARM64 and
recompute/compare real compiler identities on every entry. Standalone stages still
initialize themselves. PATH entries are deduplicated with Windows case/slash
semantics while preserving first-match order. Every stage restores its complete
caller environment on success or failure, including Qt plugin/QML and software
rendering variables left by installer verification. No compiler/dependency source,
application/encryption patch, dependency version, archive or build architecture is
changed. Cache misses still fail; all 39 signatures/ABIs remain required.

Packaging was inspected for inherited CRT/SDK/Qt and .NET assumptions: its required
values exist after the initial compiler setup, and it sets its own .NET roll-forward
policy. Installer verification still hides dependencies, restricts PATH, clears Qt
plugin/QML overrides and requires install/startup/IPC quit/uninstall. Its isolation
checks are unchanged. Evidence continues to require successful CTest, runtime
verification, SBOM/source/licensing/checksum/provenance validation and the separate
final attestation job. Restoration prevents smoke-test environment changes leaking
into that later evidence stage.

Local validation passed **71 portable tests**, actual PowerShell PATH deduplication
and environment restoration fixtures (success/failure, secret-safe size metrics),
PowerShell/MSI-helper/manifest/diagnostic tests and actionlint. The existing
native diagnostic workflow has an explicit `toolchain_probe` option: measure old
repeated initialization, exercise all five real stage-wrapper branches twice with
harmless payload fixtures and real compiler hashing/provenance comparison, reject
changed compiler fingerprints and propagated payload failures, and check two
standalone entries. This probe performs no Nextcloud/dependency compilation and
makes no installer correctness claim.

That probe then failed its first fixture stage at the **workPath** comparison:
its producer recorded `D:\a\_temp\nc/fixture`, while the real stage normalized
its argument to `D:\a\_temp\nc\fixture`. The first `-ine` condition was true,
so the previous combined `-or` guard short-circuited before comparing the other
fields. No fixture stage payload or Python compiler comparison ran. This is a
synthetic metadata bug, not evidence that a dependency/compiler check is faulty.
The producer now calls the same `[IO.Path]::GetFullPath` before generating metadata.
The guard continues to compare the stored path strictly (case-insensitive as before),
without normalizing away bad producer metadata or skipping any other comparison.
It names failing fields without exposing their values.

The retained filename `logs/compiled-checkpoint.json` contains **run-local
compilation identity metadata** used by consecutive stages, including the normal
All path. It is not an archived workspace or permission to restore one. The old
filename remains solely for evidence/debug-tool compatibility; optional archive
restoration still requires its independent signature/digest/extraction checks and
is absent from the candidate path. All six compilation fields, dependency receipt
and compiler identity digests, and actual compiler fingerprint comparison remain
mandatory.

Local executable PowerShell regressions confirm that the old mixed spelling fails
only workPath, normalized metadata passes, and independently altering each of the
six fields still fails its corresponding check. Windows-only fixtures exercise
three mixed/forward/backslash producer spellings; the native repeated-stage probe
also supplies forward-slash arguments for one complete stage cycle while retaining
normalized metadata. The rerun preserves fixture identity records and transcripts
on failure.

[Corrected native probe 47608185381](https://github.com/wicksense/nextcloud-desktop-arm64/actions/runs/47608185381)
passed at `ac0cfbce28599aa2385313e2a5a91a4bee4448f2`. Complete job logs and the
hash-verified artifact confirm 10 reused-toolchain stage calls (all five branches
twice, five forward-slash argument calls), two standalone calls, an intentional
payload failure propagated, and altered real compiler fingerprints rejected.
All 14 success/failure boundaries restored their entry environment. Reused entry
PATH stayed at 4,053 characters; active PATH was 4,064 (ordinary stages) or 4,103
(test binary prefix). INCLUDE/LIB/LIBPATH stayed at 663/386/471 characters, with
no cumulative growth. Windows producer-normalization and all six field guard
regressions also passed; all **73 portable tests** and existing PowerShell checks
passed on that native runner. The legacy repeat probe again failed on invocation
four, confirming the behavior differs from the corrected stage path.

Artifact `15970680634`, SHA-256
`d3dd917927df0b18efe3969971a0207a5b513db782397c59ae5eb89be931d01b`, is preserved
at ignored `.work/research/environment-path-native-47608185381.zip`, with complete
extraction and job log alongside it. The [preservation register](baseline-preservation.json)
records its identity and individual evidence hashes. This is environment validation
using explicit harmless payload fixtures, not an MSI test or application rebuild.
No source/compiler/dependency versions or candidate architecture changed.

The complete candidate is now eligible for the existing All phase, all 39 verified
cache-only packages, full upstream suite, MSI and isolation verification, mandatory
SBOM/source/licensing/checksum/provenance evidence, and separate final attestation.
Dispatch ID/status are recorded in the session/local handoff. The complete candidate
is not yet claimed successful. No release is authorized.

## Legacy parser correction — native targeted validation passed

[Native diagnostic 47585356609](https://github.com/wicksense/nextcloud-desktop-arm64/actions/runs/47585356609)
confirmed the exact predicted IV delimiter collision: modern fixed-vector assertion
passed, legacy decryption returned empty, all 13 original QtTest rows passed.
Its downloaded artifact hash matches GitHub's digest. This confirms the defect;
the original random failing invocation's exact input remains unknown.

The owner authorized a minimal parser correction. Official master at
`6d11987018ebb8e5e928436436fbd80813048886` still has the defect; inspected history
and public searches found no existing repair. The separate
[patch](../../patches/nextcloud/0005-legacy-cipher-boundaries.patch) and
[review record](legacy-parser-remediation.md) document all three consumers,
historical two-/three-field formats, salt handling and rejection rules.
Cryptographic algorithms, key derivation, IV generation and GCM authentication
code are unchanged byte-for-byte. Every original test/assertion remains; six
unsafe short synthetic keys are corrected. New deterministic coverage comprises
26 valid and 18 malformed rows with wrong-key and ciphertext/IV/tag tampering checks.

Local validation passed 11,446 independent format/AEAD model checks, C++ syntax
checks (not execution), all 69 portable tests, actual PowerShell strict application
of all five application patches against pinned source, nine patch hashes, path/hash
negative tests, PowerShell/MSI-helper/phase checks and actionlint. The standalone
patch also applies cleanly to inspected upstream head. All 39 dependency packages,
seals, recipes and dependency patches retain their identities; namespace remains
`102b94f44d3aa4dbbd1d06fd`. No dependency rebuild or source fallback is requested.

[Corrected native diagnostic 47590929441](https://github.com/wicksense/nextcloud-desktop-arm64/actions/runs/47590929441)
completed successfully at source `7e65862e552dc53ef73386ffbeb3d0daec8a6580`.
The complete verbose QtTest log reports **58 passed, 0 failed, 0 skipped,
0 blacklisted**, exit code 0: all 13 original rows (names compared with the failing
probe), 26 valid-format and 18 malformed-format regression rows, plus the independent
fixed-vector probe. No XFAIL/XPASS, blacklist or skip outcome occurs. Its retained
instrumented test source exactly matches the reviewed patched source plus only
the known diagnostic slot; the process exit remains a mandatory gate.

Both before/after ZIPs are preserved in ignored local `.work/research/`, with
complete extracted logs, source and metadata. Artifact `15960902941` (before)
hashes to `ddc71f6f9fddea27f6f0b9f52d865a48c33e4e2198c67672f8558ca48950182d`;
artifact `15963805162` (after) hashes to
`3b890db4faa9306a16ab5b8219ce0ee9ad461d0ba596da1933c29e5bad3efc24`.
Both match GitHub upload digests; the [preservation register](baseline-preservation.json)
records paths and individual log/source hashes. Local copies have no Actions
expiration; an independent offline copy is still recommended. Diagnostic evidence
is not itself a final candidate attestation. All six dependency signature
verification records are retained; cache restore reports 39 packages in the same
namespace, and dependency installation explicitly requires binary cache only.

The next authorized dispatch is the unchanged complete native `windows-11-arm`
`build-arm64.ps1 -Phase All` candidate path: full CTest suite, MSI packaging and
isolated installation verification, checksums, combined SBOM, corresponding
source/licensing bundle and build provenance, followed by the separate final
attestation job. No dependencies are rebuilt, no workspace checkpoint is used,
and no failure gate or workflow is changed. The dispatch ID is recorded in the
session/local handoff. Success of these remaining stages is not yet claimed.
The upstream report remains a local review draft and has not been submitted.
Independent security re-review, live E2EE compatibility and physical-device
validation remain required; publication and release approval stay disabled.

## Previous complete candidate — 47580906765 failed upstream testing

[Run 47580906765](https://github.com/wicksense/nextcloud-desktop-arm64/actions/runs/47580906765)
restored all 39 sealed packages without fallback, compiled natively and staged the
application. CTest ran all 104 registered executables: 103 passed and only
`ClientSideEncryptionTest` failed. Its legacy symmetric-decryption slot returned
empty instead of `bar`. The final 13/13 display was an automatic diagnostic rerun
of that executable; the original failure remained fatal. Packaging/evidence/final
attestation did not run. The full hash-verified diagnostics are preserved locally.

[Failure analysis](test-failure-47580906765.md) compares all tests and runner,
compiler, source, application patch and OpenSSL identities with the earlier 104/104
Qt 6.11.2 baseline. A deterministic local model identifies an upstream legacy
`fA==` delimiter collision with a random IV suffix: 255/256 legacy cases pass,
while all 256 modern cases pass. Authentication correctly rejects the truncated IV.
The failed CI invocation did not capture its random input, so exact causation still
needs native confirmation; no Qt rollback or hardening reduction is justified.

The existing diagnostic workflow now opts into a fixed public-input testcase only
when explicitly dispatched for `ClientSideEncryptionTest`. It retains every original
test and unmodified application code, restores original source bytes, and must
report the expected native legacy-decryption failure rather than waive it. Local
PowerShell validation exercises opt-in instrumentation and failure restoration.
A targeted diagnostic launch will be recorded in the session/local handoff; no
complete candidate retry will be dispatched in this diagnostic step. The proposed
repair is a minimal reviewed legacy-boundary parser correction with deterministic
and tamper-rejection regressions, followed by targeted native verification first.
No parser fix has yet been applied. All dependency pins, checkpoint-free candidate
wiring and release approval restrictions remain unchanged.

## Current candidate path — approved simplification, 2026-12-05

This section supersedes historical checkpoint-based handoff instructions below.
The owner approved removing the compiled-workspace archive from the mandatory
candidate path. It is an incremental-debugging optimization, not necessary to
establish final artifact integrity when all stages share one runner.

- [Run 47572450967](https://github.com/wicksense/nextcloud-desktop-arm64/actions/runs/47572450967)
  compiled every native application/test/shell/helper target, then stopped at
  archiving before tests or packaging. No new installer candidate passed.
- [Probe 47578418857](https://github.com/wicksense/nextcloud-desktop-arm64/actions/runs/47578418857)
  reproduced a native Windows tar access violation on a Unicode/read-only fixture;
  plain ASCII archives succeeded. Python created a full diagnostic archive but
  its validator rejected Windows backslash symlink targets. No unsafe extraction
  occurred. This archive backend is not claimed validated; further repair is
  deferred because it is outside the required candidate path.
- [build-arm64.yml](../../.github/workflows/build-arm64.yml) now restores the same
  39 verified packages and invokes the unchanged `build-arm64.ps1 -Phase All` in
  one native `windows-11-arm` job. The candidate exposes no source-only override.
  Exact producer signatures, source/workflow/run identities, package digests,
  compiler fingerprints and vcpkg ABI/cache-only checks remain unchanged.
  Official libp11 and application integration targets still compile normally.
- All upstream tests, staging, MSI generation, architecture/import/mitigation and
  version checks, isolated install/startup/uninstall, SBOM/schema/runtime ownership,
  corresponding source/notices, checksums and provenance remain required. Every
  stage failure fails the job. A failed build may retain an explicitly unverified
  MSI for diagnosis, but cannot upload or attest a verified candidate bundle.
- The separate final Ubuntu attestation job depends directly on successful build
  completion. OIDC/write permissions remain absent from the compiler. No workspace
  archive is created, transferred, sealed or restored in this candidate workflow.
  Compilation identity metadata remains checked and included in final provenance.
- Archive probes are explicitly dispatched debugging options, default false, in
  the existing diagnostic workflow. Historical checkpoint restore still requires
  its original attestation/digests and safe extraction. An unsigned local debug
  archive is not an accepted restore input. No new archive mechanism is added.
- All 39 packages, source artifacts, signatures and preserved historical installer
  remain intact. Dependency patches, recipes, manifest, lock and toolchain inputs
  are unchanged; namespace remains `102b94f44d3aa4dbbd1d06fd`.

Local validation passed 69 portable Python tests, including six candidate-path
regressions covering cache-only execution, mandatory stages, verified-upload gates,
separate signing permissions and installed-runtime isolation. PowerShell syntax,
native MSI inspection helper compilation, dependency phase/feature partition,
all eight actual patch paths/hashes and 14 malformed-path cases passed. YAML
parsing, actionlint and `git diff --check` passed. The actual compilation-input
fingerprint remains `78b265135e1671ff3484c7a7c1325dbadd4fd5108395cc58ea06fb37daca0e4c`.
These are local policy/parser checks, not Windows application or MSI validation.

After protected-main merge, dispatch the complete candidate once. The launch ID
will be recorded in the session handoff and local `.work/research/` evidence;
no long-running CI polling is required. Expected retained output is the verified
installer ZIP with MSI, SHA-256 manifest, SBOMs/runtime ownership, corresponding
source/notices and provenance, plus final GitHub attestation and diagnostics.
Remaining requirements are a successful native end-to-end candidate,
preservation/verification of its evidence and final attestation, independent
security re-review and physical ARM64-device testing. Release approval flags
remain false. No installer release is authorized or published by this change.

## Resume status — 2026-12-05

- [Dependency run 47561503685](https://github.com/wicksense/nextcloud-desktop-arm64/actions/runs/47561503685)
  passed Base, SVG/icons, parallel QML/Qt5Compat and remainder compilation, all
  four independent sealing jobs and the fresh-runner complete-graph cache-only
  verification. Base restored the existing 25 foundation/Qt Base packages;
  only the remaining 14 binary packages compiled. No features were disabled.
- The exact main commit `ffe2d33f834151e9afaea692d646ab881917f29f`, signer
  workflow, hosted runner and run/attempt invocation were independently verified
  for all four signatures with official GitHub CLI. Individual successful jobs
  were checked through the API. Warm verification is corroborated by its actual
  successful job and command log, not a separately signed warm attestation.
- All 42 run artifacts (751,344,064 bytes), including packages, sources, seals,
  signature bundles and diagnostics, are now preserved locally with matching
  outer SHA-256. All 65 inherited source artifacts (677,287,945 bytes) are also
  local. Every signed inner package/source digest was checked across the complete
  graph: 39 binary packages and 79 source artifacts. Existing installer/checkpoint,
  foundation and Qt Base copies remain intact. An independent offline backup
  remains necessary; these VM copies have no Actions expiry.
- Non-executing inspection of every package found 355 native ARM64 PE images.
  ASLR/high-entropy-ASLR/DEP pass, with CFG on every executable-code image;
  the two ICU data-only images use the existing structural applicability check.
  All six restored stage compiler/configuration identities match the actual
  fresh native runner. Supplier metadata includes 39 vcpkg SBOMs and 10 native
  Qt SPDX documents. These are dependency checks, not a completed payload SBOM.
- Warm verification forbade source fallback and restored all 39 packages.
  Download/signature/package restoration took 217.73 seconds; vcpkg installation
  took 31.18 seconds, including 17 seconds restoring its package archives. The
  complete-manifest native verification portion took 72.05 seconds. These are
  measured warm stages, not a predicted client-build duration or a reproducibility
  claim. CPU/memory and individual stage diagnostics are retained.
- [dependencies.lock.json](../../config/dependencies.lock.json) now selects the
  complete successful graph ahead of both verified foundation/Base parents.
  Keep all three producers: seals emit only newly produced outputs and do not
  recursively restore their materials. No wildcard or failed-run exception is used.
  Immutable IDs, signature/statement digests and local evidence locations are in
  [baseline-preservation.json](baseline-preservation.json).
- Local source-resource validation found an evidence-only blocker: Meson's SPDX
  lists a standalone COPYING resource, while caching retained its source tarball.
  The exact SHA-512 matches the tarball's original COPYING member. Installed
  copyright is reformatted/combined and does **not** match, so it cannot substitute.
  Evidence assembly now reads regular archive members without extracting their
  paths, retains only an exact SPDX SHA-512 match under downloads, and includes
  that supplemental file in the existing source bundle. The actual first match
  is the identical Apache-2.0 text in the verified KArchive archive; the exact
  origin is recorded, and Meson's own COPYING was independently matched too.
  Missing/altered resources
  still fail. The production parser passed all 39 actual supplier SBOMs and all
  17 HTTPS/SHA-512 resources against captured verified archives. The archive-level
  source provenance and all original archives remain retained.
- Local validation passes 57 Python tests, including captured Meson SPDX metadata,
  exact-hash TAR/ZIP resource retention, changed/missing resource rejection and
  path isolation. PowerShell syntax/native-helper compilation, phase-selector
  checks and actionlint also pass. No dependency recipes/compiler configuration,
  application logic, upstream tests or workflow architecture changed.
- Prevent self-review remains disabled for the sole maintainer; mandatory owner
  approval, disabled administrator bypass and main-only deployment remain.
  Exact-candidate promotion policy remains enforced. Both release approval flags
  remain false, and no publication workflow or installer release was triggered.

## Next application candidate — handoff

After the reviewed cache lock is merged, dispatch the existing Native ARM64 build
workflow on protected main with the pinned official Nextcloud 35.0.5 source and
`source_only=false`. It requires the complete sealed cache and matching native
compiler fingerprints; a missing ABI fails instead of recompiling dependencies.
The official libp11 integration and application/test/shell/MSI targets still compile.
No additional build service, cache provider or workflow is introduced.

Expected stages are native client compilation; a separately sealed compiled
checkpoint; the full upstream CTest suite on a fresh ARM64 runner; independent MSI
packaging; complete payload/import/mitigation/version and actual install/offscreen
startup/uninstall checks; combined CycloneDX/schema/runtime ownership validation;
corresponding-source/notices and checksums; and GitHub provenance attestation for
the verified evidence ZIP. Failures remain visible and prevent a verified candidate;
completed dependencies and a successful compiled checkpoint remain reusable.

The launch ID is recorded locally after dispatch. Do not poll a long compilation
in this session. Subsequent work is to verify and preserve the candidate evidence,
triage actual failures with targeted stages, obtain independent security re-review,
and perform the [physical-device and migration checklist](../testing.md). None of
these new application/installer/device checks is claimed passed here. No release
publication is authorized; the historical working MSI remains evaluation-only.

## Application attempt 47570852645 — failed before compilation

[Run 47570852645](https://github.com/wicksense/nextcloud-desktop-arm64/actions/runs/47570852645)
used signed main commit `cadfd48e84e9949816923cfe450d02a780ad9b27`.
Its restore step passed and the actual job log records all 39 attested binary
packages restored. The application step then rejected the first official CVE
filename because its case-sensitive path expression accepted only four-digit
numbered lowercase names. No application compilation/checkpoint, upstream tests,
MSI or candidate evidence completed in this attempt. The dependency artifacts,
attestations and local preservation remain intact.

## Patch filename validation repair — 2026-12-05

The path expression now accepts the existing numbered names plus dependency-only
`CVE-YYYY-ID-qtmodule-MAJOR.MINOR[-NNNN].patch` names. Uppercase is limited to the
literal CVE prefix, periods to the version separator, and absolute `\A`/`\z`
anchors reject trailing newline input. Traversal, extra directories, backslashes,
drive paths and alternate streams remain forbidden. Every patch still requires
its original SHA-256 before application; strict Git checks/application are unchanged.

The actual PowerShell script passed an isolated fixture containing every path and
original hash from the real eight-entry manifest, including all three CVE files.
It rejected 14 malformed/unsafe names and incorrect hashes for all eight entries.
The same unmodified production script then ran against a clean checkout of pinned
upstream `ff17eae15133515d7bf9031f47cc6be271b140ca`: all eight hashes passed,
all four application patches applied with strict checks, and `git diff --check`
passed. Logs are retained locally under `.work/research/patch-validation-*.log`.
The 57 Python tests, PowerShell/native-helper and phase checks, and actionlint pass.

Other consumers were inspected: Qt overlay preparation accepts the official names
verbatim and checks their hashes; checkpoint/publisher/evidence consumers compare
manifest digests or exact documents and impose no conflicting filename expression.
They require no change. Dependency patch names/contents, manifest, producer lock,
recipes and compiler settings are unchanged; the dependency cache namespace remains
`102b94f44d3aa4dbbd1d06fd`. Retry with `source_only=false`: restore still verifies
the existing signatures/digests and requires matching compiler identities and exact
vcpkg ABIs, with dependency source fallback forbidden. No Qt rebuild is authorized
by this repair. Publication flags remain false. Candidate tests, MSI/evidence,
independent re-review and physical-device validation remain pending.

## Application attempt 47572450967 — compilation passed, archive failed

[Run 47572450967](https://github.com/wicksense/nextcloud-desktop-arm64/actions/runs/47572450967)
successfully completed native application/test/shell compilation from signed main
`270142aa398ab8a20364f57350ca731ea7e10428`. Its cache-only dependency installation
passed in 37.78 seconds. The compiled metadata is retained, but the application
binaries were not uploaded because the following tar archive step failed.

The retained `arm64-diagnostics` artifact 15956190821 was downloaded and its outer
SHA-256 verified: `b5f5f800f9fb0d3402a47254e8e30f6b91c00b8ec2b934e91dc52a4a6123033e`.
The complete job log is local. Tar failed within about two seconds, without a
retained native exit code, stderr, executable identity or final archive size.
Initial build-drive free space was 234,372,247,552 bytes; this is not a measurement
at archive failure. Those observations do not establish the cause. Tests, MSI,
checkpoint sealing and candidate evidence did not run.

The existing diagnostic workflow now has an explicit checkpoint-only probe. It
captures the selected tar executable/version/hash, actual native exit status and
stderr, Windows application crash events, volume space, path/permission facts and
archive size. A small read-only/Unicode fixture precedes the real cache-only/source
layout. It compiles no application or dependency and emits diagnostic evidence,
never a compiled checkpoint or verified installer. Production checkpoint signature
requirements are unchanged. Identify the failure and validate the eventual repair
on native Windows ARM64 before recompiling the application. All 39 dependency
packages remain pinned and preserved; no Qt rebuild or publication is authorized.

## Checkpoint archive repair — native access violation reproduced

Diagnostic [47576191271](https://github.com/wicksense/nextcloud-desktop-arm64/actions/runs/47576191271)
first stopped in diagnostic executable selection: `Get-Command` returned two
matches. That probe did not launch tar and is not evidence about tar's failure.
Scalar selection was corrected and the multiple-match case reproduced locally.

Corrected probe [47576874295](https://github.com/wicksense/nextcloud-desktop-arm64/actions/runs/47576874295)
reproduced the silent archive failure on a tiny fixture, before dependency transfer:

- Selected executable: `C:/Windows/system32/tar.exe`, Windows bsdtar/libarchive 3.8.9,
  product version 10.0.26100.9711, SHA-256
  `b1a50d2b343d305e59f70f462052e59386c2804f9a981b8591ac22bf596493ed`.
- `--version` passed; gzip creation exited -1073741819 / `0xC0000005` (access
  violation), with empty stderr/stdout and a zero-byte archive. Build-drive free
  space was 236,085,059,584 bytes. No Windows application crash event was retained.
- Artifact 15957030163, SHA-256
  `0cf83f28041ec57c0ed348e1ef958d7206610ff4b78df4db40c190537e4511ce`,
  is verified and preserved locally with the complete job log. The original run's
  exact exit status was lost, but its silent immediate failure is reproduced by
  the same default native archive command. Archive size/disk exhaustion is not
  required to trigger this failure. Separate ASCII/compression probes and the
  replacement backend round trip are the next native checks.

Checkpoint creation/restoration now use the existing Python standard-library
PAX/gzip backend rather than the crashing Windows archive creator. The archive
filename/format, immutable upload digest, separate successful-compilation sealer,
full workflow/ref/commit/run identity and signature verification remain enforced.
Extraction still checks the signed SHA-256 and every member/link before writing;
the stdlib data filter adds another restriction. Unexpected NTFS junctions fail
instead of being followed. The CLI offers no unsigned production restore mode.
Creation records exact error tracebacks, disk space, sizes, timing, member counts,
backend version and digest in producer diagnostics; the signed statement also
retains that report. Native tar exit codes and stdout/stderr remain captured by
the targeted diagnostic.

A smaller snapshot is possible, but trimming it is not the repair for a process
that crashes on a tiny input. The existing snapshot is retained because:

- `client-build`, source checkouts/Git metadata and generated assets are used by
  installation, upstream tests, incremental diagnosis and patched-source inventory.
- Installed dependencies/status/supplier SBOMs, downloads, recipes and overlays
  provide runtime deployment and the exact corresponding-source/SBOM inputs.
- libp11 and WiX source, packages/SDK/CLI, logs, toolchain and source locks are used
  by packaging, provenance and licence validation.

Only the two existing redundant vcpkg buildtrees/packages exclusions are retained.
The producer's self-describing archive report is excluded to avoid self-reference;
it has no test/packaging dependency and is bound in the separately signed statement.
No additional runtime, source, test or licence input is removed.

Local verification passes 63 Python regressions, including real creation/extraction,
wrong digest and unsafe member rejection before writes, and the production signature
gate. A 64 MiB incompressible/Unicode/read-only/long-path fixture passed the same
round-trip driver locally. PowerShell/manifest/native-helper/phase checks and
actionlint pass. Native complete-cache round-trip validation remains pending;
application recompilation is forbidden until that targeted workflow passes.
All 39 package pins and the cache namespace remain unchanged. No publication is
authorized; candidate testing, independent re-review and device checks remain gates.

## Dependency relationships and parallel execution

The selected official vcpkg recipe metadata was inspected at Qt recipe commit
`4caebdfcae001b8edc7c09b52cd89a46ae3b617a` and registry commit
`a7ec8170916d8c01ce1efc151de2b36aec45702b`:

- Qt Declarative directly depends on Qt SVG, shader tools and language server.
  It cannot run independently of SVG. Qt5Compat enables its QML feature by
  default; preserve it with the QML branch, rather than disabling functionality.
- Qt Tools' selected Linguist feature requires Designer/Base, not its optional
  QML feature. Qt translations and the credential/KArchive translation dependencies
  share those tools. HTTP server, WebSockets (without its unselected optional QML
  feature), KDSingleApplication and the remaining archive dependencies do not
  require Declarative. They form the independent remainder branch.
- Both branches retain the exact original dependency entries, including defaults,
  host requirements and explicit features. Only phase selection changed; recipes,
  source pins, Qt Base feature/ABI inputs and compiler flags are unchanged.
  The orchestration namespace changes with the selector scripts; explicitly pinned
  older seals remain accepted only with matching compiler identities and exact
  vcpkg-selected ABIs. The resumed Base gate forbids source fallback.
- The existing `full` job compiles the `remainder` manifest alongside `qml` after
  `seal-icons`; `warm` waits for both independent seals and installs the unchanged
  complete manifest with source fallback forbidden. A `full` stage seal alone is
  not evidence that the complete dependency closure passed the combined gate.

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

| Finding | Current resolution and evidence | Remaining risk / verification requirement |
| --- | --- | --- |
| F-01 GitHub enforcement | **Implemented; settings re-read.** Active main ruleset 28819201 requires PRs, signed commits, strict `portable` check and resolved conversations; no bypass actors. GitHub-owned/SHA-pinned Actions enforced. Protected release environment retained. See [handoff](final-candidate-47613580097.md#independent-review-and-physical-device-gates). | Sole-maintainer PR approval count is zero; owner can edit settings. Release approval is an explicit manual owner gate with self-review allowed, not independent review. 2FA/token hygiene unverified. No paid upgrade was required for current public-repository controls. |
| F-02 real-device behaviour | **Partially resolved; production gate open.** Final 104/104 executables passed; complete raw logs enumerate 18 upstream skips and 34 upstream XFAIL records, not hidden successful assertions. MSI now tested at default Program Files location with dependency isolation. Exact counts/limitations in [receipt](candidate-47613580097.json). | Two JUnit outputs truncate at 10 MiB; complete API-hash-preserved diagnostics retain all 102 QtTest totals. Diagnostics have no separate Sigstore signature. Physical login/credentials/TLS/live sync/Explorer/VFS/interruption/migration/E2EE and data-preserving uninstall remain unperformed; require [device checklist](../testing.md#physical-windows-arm64-checklist). |
| F-03 failed-run exceptions | **Manual exception mechanism removed; staged provenance verified.** Explicit lock selects successful verified/sealed stages, not newest/failed runs. Generic per-package verifier proves positive original completion, current ABI/compiler identity and runtime probes before separate sealing. Final build consumed 39 packages with source fallback forbidden; all six seals reverified and all package bytes preserved. | Foundation source run's later Qt failure remains recorded. This is verified individual-stage lineage, not a claim of a single cold successful build. Owner explicitly accepted independently attested stages. Runner/compiler/source trust remains, as for any source build. |
| F-04 persistent poisoning | **Deterministic signed consumer boundary implemented and exercised.** Locked workflow/full-ref/exact-commit/run-attempt, compiler files/configuration, input hashes, artifact digests and inner package digests verified. Final restore record and all six signed manifests are in the attested ZIP. 118 preserved outer/inner package/source digests rechecked locally. | A valid producer signature does not prove a compromised runner or supplier benign. Same-user runner processes remain a trust boundary. Unsealed output cannot enter the approved consumer lock. |
| F-05 missing evidence/retention | **Candidate evidence gap closed; distribution retention gate open.** Complete bundle, separate final signature, 136 internal checksums, 135 provenance subjects, combined SBOM, supplier originals, source inventory and notices verified. Original evidence and new complete artifacts preserved locally; README install recommendations removed. [Exact handoff](final-candidate-47613580097.md). | GitHub expires both final artifacts on 2027-03-06. Same-VM copies need independent backup; no permanent public source offer. License metadata is not fully normalized; supplier/Qt terms and embedded notices need reviewer clearance. Two macOS-only upstream dangling links have Windows separators; no required Windows source file is missing. |
| F-06 Qt | **Known Qt update/backports implemented and validated.** Qt 6.11.3 plus three official post-release security patches and upstream HSTS patch, with included fixes justified by tag ancestry. Native dependency compilation/sealing/cache-only restore and final 104-suite/runtime-version checks passed. [Security decision](#qt-security-update-decision), [patch register](../../config/qt-security.json). | No claim that schema checks establish absence of vulnerabilities. Original audit did not finish every non-Qt port's vulnerability review; ongoing component/security review remains necessary. |
| F-07 tag called main | **Resolved and tested.** Full refs and exact source/workflow identities required; regression rejects `refs/tags/main`. Active ruleset 28819204 prohibits main-tag creation/update/deletion; 28819205 prevents release-tag mutation/deletion. Final certificate identifies `refs/heads/main`. | Repository administrator can change settings; signatures must be checked with the exact documented identity rather than repo name alone. |
| F-08 attestations vs approval | **Consumer/promotion distinction implemented.** Exact-candidate hash/run/attempt/source approval, protected environment and device record required by publisher; read-only bundle policy checks passed for this frozen candidate. Strict verification commands and historical `releaseApproved:false` documented. | Attestation is build identity, not approval. `sourceCandidate:false` means selected official source pin, not production approval. Both release flags remain false; no live promotion attempted. |
| F-09 payload | **Overbroad deployment corrected and MSI inspected.** Qt deployment/import closure plus explicit dynamic runtimes replace blanket DLL/share copying. All 1,653 payload files inventoried; none of the excluded test/Designer/QML-debug DLLs shipped. 67 notice/license files retained. | Offscreen platform, legacy crypto provider and Microsoft shader support are deliberate. Hosted startup/import checks do not prove every dynamic feature on a physical device. Supplier SBOMs describe build dependencies too; their presence does not mean their DLLs ship. |
| F-10 CFG | **Resolved for applicable code.** All 39 source packages' hardening was verified; missing application MODULE linker flags corrected. Final independent read-only inspection confirms all 122 payload and three embedded images AA64 with ASLR/high-entropy ASLR/DEP and CFG on every applicable code image, including Explorer DLLs/helper. | Data-only applicability is structurally proven, not a filename exemption. This is hardening, not proof of memory safety. |
| F-11 installer identity/upgrade | **Identity and automatic replacement corrected; device migration gate open.** Distinct unofficial manufacturer, UpgradeCode and install directory; official product detect-only guard; NSIS uninstall action removed. Final MSI tables and hosted migration-policy/default-install checks passed. | Existing-client block is still to be exercised with an actual official client on a disposable device. Shared account/URL/COM identity prevents supported side-by-side use. Explicit uninstall-and-switch required in both directions; official installers cannot be made aware of this build. VBScript warning retained separately; no automatic engine enablement. |
| F-12 WiX replacements | **Fail-open transformations corrected and exercised.** Registered transformation asserts exact matches/conditions and validates XML/MSI identity, scope, architecture, update/migration policy and version. Final authoring is in the signed bundle; no unexplained warning suppression added. | Future upstream authoring changes must fail rather than silently skip a replacement. Original elevated custom-action behavior still merits independent review; final embedded PEs were inspected. |
| F-13 candidate automation | **Predicted failure path corrected; live scheduled behavior unverified.** Durable reservation branch is created before compilation; discovery deduplicates branches/PRs, including failed candidates. Actions PR creation setting enabled. Regression checks passed. | Original finding was a prediction, not an observed failed scheduled run. No new maintenance workflow was triggered during freeze; end-to-end next-release discovery/PR behavior remains to be observed. Failed patches/tests still block candidates. |
| F-14 README | **Corrected for frozen candidate.** Evaluation-only status, five application patches including date/parser logic, dependency patches, exact new evidence link, test granularity and open device gate documented. Old installation recommendations remain removed. | Frozen handoff/receipt identify exact bytes; documentation updates are not a new implementation approval. Earlier dated investigation sections are historical, not current pending-stage instructions. |
| F-15 newest main after producer | **Automatic client dispatch removed.** Dependency completion workflow reports results only. Immutable producer identities are selected explicitly; final provenance records them and final orchestration commit independently. | Different producer/application commits are expected and acceptable only with exact signed inputs/compiler/ABI/output identity checks; no inferred equivalence from an ancestor relationship alone. |
| F-16 paths | **Accepted informational observation.** Public hosted-runner build/PDB paths remain embedded; installed Qt uses relative configuration. | No private workstation paths established; no bit-for-bit reproducibility claim. No core change justified. |
| F-17 OpenSSL defaults | **Accepted informational observation.** Admin-only configuration locations remain within Windows administrator trust; explicit legacy provider deployment is recorded and hashed. | Administrator-installed OpenSSL configuration can affect defaults. TLS trust is not redirected and verification is not disabled. Review real-device certificate behavior; no unrelated OpenSSL path redesign during freeze. |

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

The full dependency graph now passes cache-only verification and is pinned with its
foundation/Base parents. The next workflow compiles only the application and its
source-built integration targets, preserving all upstream tests. It independently
seals the compiled checkpoint before testing or packaging. Test, MSI or evidence
failures can therefore be diagnosed from retained compilation outputs instead of
repeating source dependency builds. The Meson source-resource correction was
validated locally against actual sealed outputs before another native application
attempt. Packaging/evidence fixes can reuse sealed compiled checkpoints when
their compilation inputs still match.

## Repository settings and usable sole-maintainer release approval

The active main and tag rulesets, required portable check, signed commits, resolved
threads, SHA-pinned GitHub-owned Actions, read-only default tokens and force-push/
deletion restrictions remain unchanged. On the owner's explicit instruction,
GitHub's release environment was updated with only `prevent_self_review=false`.
A before/after API comparison confirmed the same required owner reviewer, same
main-only deployment branch rules, and `can_admins_bypass=false`. No paid feature,
new credential or authentication change was needed. Public repository controls
support this setting; GitHub still pauses every publication job for manual review.

This is practical for a sole maintainer: wicksense can dispatch and then explicitly
approve that deployment. It is **owner review, not independent human review**.
Current repository policy and the exact-candidate approval file must also permit
publication. An account administrator can still edit protections, and account
2FA status was not exposed by the API; that owner-account trust boundary remains.
The previous self-review deadlock is resolved without removing the manual gate.

The candidate-promotion policy issue is resolved in the publisher:

- Schema 2 approval identifies the exact candidate run, attempt, signed
  orchestration commit, verified-build ZIP SHA-256, MSI SHA-256, upstream commit,
  independent audit digest and passed physical-device record.
- The successful manual build must be on main ancestry of the later protected
  approval commit; it need not equal that newer commit. Full-ref/exact-commit/
  workflow attestation verification must identify the same run attempt.
- Original artifact digest, bundle digest, every internal file digest, current
  upstream/dependency/security pins, patch manifest, required verification/SBOM
  results and corresponding-source policy fingerprints must match. Compiler,
  runtime, packaging or verification policy changes require a newly validated
  bundle; merely accepting any ancestor would be insufficient.
- Build-time `candidate` and `releaseApproved` flags remain historical facts in
  the signed ZIP. Later explicit approval authorizes those exact bytes without
  editing the bundle or rebuilding solely to flip flags. Release tags target the
  actual candidate commit. Main movement while approval/verification is in flight
  requires redispatch/review, not recompilation of unchanged candidate inputs.
- Local tests exercise a complete mocked promotion and reject altered bundle/
  installer hashes, wrong run/attempt/commit/ref/workflow, forks/non-ancestors,
  failed runs, changed security inputs/pins, missing approval/reviewers and failed
  verification/SBOM evidence. No live publication has been attempted. Both
  approval flags remain false and the exact-candidate fields remain unset.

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
