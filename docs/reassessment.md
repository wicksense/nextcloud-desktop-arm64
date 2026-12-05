# Baseline build reassessment — 2026-12-04

## Current decision and result

Keep the existing pinned vcpkg/MSVC/WiX path. The working baseline now has native
compilation, **104/104 upstream tests** and successful MSI installation/startup/
uninstallation checks. See [installer-only run 47455807293](https://github.com/wicksense/nextcloud-desktop-arm64/actions/runs/47455807293)
and the final evidence section below. The remaining gates are independent review,
physical/live-server/upgrade validation and the combined distribution bundle.
No release was published. The following sections preserve the reassessment and
failure evidence that preceded this successful baseline.

## Evidence reviewed before the baseline attempt

The focused date-boundary regression is now passed; the evidence below supports
one cached application compilation to create the first retained checkpoint.
Keep the existing pinned vcpkg/MSVC/WiX path and all accepted binary packages.
The latest complete application compilation already succeeded in
[47438468033](https://github.com/wicksense/nextcloud-desktop-arm64/actions/runs/47438468033).
Its CTest run passed 76 tests, failed DateFieldBackendTest, and left 27 unrun.
There is no MSI or installed-client startup result yet.

The focused [diagnostic 47443332321](https://github.com/wicksense/nextcloud-desktop-arm64/actions/runs/47443332321)
proved the assertion at official `test/testdatefieldbackend.cpp:84`: minimum date
2026-11-29 becomes 2026-11-28. The actual runner is Pacific Standard Time, UTC-8,
contrary to the UTC setup in the runner-image build script. The two boundary
setters interpret UTC epoch milliseconds as local dates, while their getters and
the ordinary date setter use UTC. This is an existing upstream application bug,
not an ARM64 instruction-set failure. The port's corresponding UTC fix was
previously excluded because it was unrelated to architecture; that exclusion now
blocks the unmodified upstream test and leaves a demonstrated user-facing defect.

Adopt only the two boundary conversions from reviewed krotkeN commit
`4935933af4758e94ff79994729aecf932b57ee95`. Do not import its updater changes,
new assertions or incidental rewriting of the already-correct ordinary date setter.
Do not set the main test suite's timezone to UTC to hide the defect. First compile
only the actual date backend plus a small regression executable: original source
must fail in Pacific time and pass in UTC/Tokyo; patched source must pass in all
three. This uses cached Qt Base and compiles no Nextcloud GUI/QML library. It is
additional causal evidence, not a replacement for the full upstream test suite.

The same completed diagnostic compiled NCMsiHelper64.dll as AA64. Its imports are
only advapi32, kernel32, msi, shell32 and version; the static-runtime correction
passed its audit. This establishes the helper's architecture/imports, not MSI
installation success.

## Complete CI history audit

The repository API returned 45 runs through diagnostic 47443332321, with no
second page: 27 successful repository/dependency checks, 12 failures, five
cancellations and one skipped consumer. All unsuccessful runs are listed here.
Failures discovered during bootstrap are distinguished from remaining blockers.

| Run | Observed result / diagnosis | Current disposition |
| --- | --- | --- |
| [47322844059](https://github.com/wicksense/nextcloud-desktop-arm64/actions/runs/47322844059) | Portable patch hash check failed after Windows line-ending conversion | LF policy fixed; subsequent checks pass |
| [47323309179](https://github.com/wicksense/nextcloud-desktop-arm64/actions/runs/47323309179) | Native MSVC environment import failed in vcvarsall command quoting | Corrected raw cmd invocation; native compiler subsequently works |
| [47323498457](https://github.com/wicksense/nextcloud-desktop-arm64/actions/runs/47323498457) | Cancelled early attempt | No independent compiler diagnosis asserted from cancellation |
| [47324164994](https://github.com/wicksense/nextcloud-desktop-arm64/actions/runs/47324164994) | QtDeclarative object path reached 263 characters | Short physical work root; QtDeclarative subsequently compiled |
| [47332153435](https://github.com/wicksense/nextcloud-desktop-arm64/actions/runs/47332153435) | Cancelled early path workaround attempt | Replaced by physical-path retry; no successful candidate |
| [47333014640](https://github.com/wicksense/nextcloud-desktop-arm64/actions/runs/47333014640) | Dependencies completed in about 98 minutes, then first SVG conversion stalled until six-hour timeout | Plugin paths, renderer deadline and real SVG preflight subsequently passed; not five hours of Qt compilation |
| [47393019832](https://github.com/wicksense/nextcloud-desktop-arm64/actions/runs/47393019832) | Cache bootstrap repository REST URL returned 404 | Canonical URL fixed |
| [47393269373](https://github.com/wicksense/nextcloud-desktop-arm64/actions/runs/47393269373) | Cleanup deleted a download while incremental persistence read it | Retain downloads; completed packages survived and were reused |
| [47394950947](https://github.com/wicksense/nextcloud-desktop-arm64/actions/runs/47394950947) | QML cache reader rejected legitimate MSYS archive basename containing tilde | Strict filename allowlist corrected; Base packages retained |
| [47395243332](https://github.com/wicksense/nextcloud-desktop-arm64/actions/runs/47395243332) | Foundation cache probe hit the same tilde validation error | Subsequent cache-only probe passed |
| [47395784064](https://github.com/wicksense/nextcloud-desktop-arm64/actions/runs/47395784064) | Queued/superseded cache run cancelled | No new compiler blocker established |
| [47397478792](https://github.com/wicksense/nextcloud-desktop-arm64/actions/runs/47397478792) | Queued/superseded cache run cancelled | No new compiler blocker established |
| [47397920938](https://github.com/wicksense/nextcloud-desktop-arm64/actions/runs/47397920938) | Source phases passed; warm check incorrectly excluded inherited package epochs | Restore scope fixed; packages retained |
| [47412043409](https://github.com/wicksense/nextcloud-desktop-arm64/actions/runs/47412043409) | Consumer skipped after unsuccessful producer | Expected dependency gate |
| [47414022103](https://github.com/wicksense/nextcloud-desktop-arm64/actions/runs/47414022103) | Client icon generation failed: our ICO helper misparsed ECM's raw PNG argument | Parser corrected, PNG bytes preserved; subsequent client compiled |
| [47419226205](https://github.com/wicksense/nextcloud-desktop-arm64/actions/runs/47419226205) | main.cpp called session-management API omitted by our Qt feature selection | Standard features restored; source graph, API preflight and full client compilation passed |
| [47438468033](https://github.com/wicksense/nextcloud-desktop-arm64/actions/runs/47438468033) | Full native compilation passed; date-boundary unit failed | Confirmed remaining test blocker; 27 later tests still unknown |
| [47443332321](https://github.com/wicksense/nextcloud-desktop-arm64/actions/runs/47443332321) | Targeted original test reproduced UTC/local boundary defect; native helper audit passed | Supplies exact assertion, environment and helper-import evidence |

The successful dependency producer
[47423275878](https://github.com/wicksense/nextcloud-desktop-arm64/actions/runs/47423275878)
installed all 38 required packages on a fresh native runner with source compilation
forbidden. Dependency restore/preparation/preflight took 3m41s; transfer varies.
The namespace remains `87fbb5deb1544d97829cb326`. Application patches and phase
separation do not change library inputs. Do not purge or rebuild these packages.

## Comparison with demonstrated port builds

The original source review remains pinned in [source-evidence.json](source-evidence.json).
This reassessment additionally inspected successful job logs, without executing
port binaries or scripts:

- [krotkeN vcpkg/official Qt SDK build 47368383471](https://github.com/krotkeN/desktop/actions/runs/47368383471),
  commit `35d2c5bd84e78628fb6daf9c58e73e17bcdf699a`: native compilation and WiX 5
  packaging succeeded. Its first suite reported 106/107 passing; an encryption
  test passed on retry. Our gate continues to preserve original test failures.
- [krotkeN Craft PoC 47392117122](https://github.com/krotkeN/desktop/actions/runs/47392117122),
  commit `514cd71c2c8e9018977ca452d904fef0ec6b4d5b`: native compilation,
  105/105 tests and WiX 5 MSI step passed. Dependencies were cached; this is not a
  cold timing. It uses Craft fork `de81b64edb562007fea7ec5f9356452acd51b557`
  plus two forked blueprint branches and unpinned CraftMaster. Those additional
  fork deltas have not received the same dependency review as our current closure.
- [Dudiebug release 46558072482](https://github.com/Dudiebug/nextclouddesktoparm/actions/runs/46558072482),
  commit `6b65b86359c64a805652bad479d89d47811ac4b9`: Craft dependency checkpoints,
  compilation/tests and NSIS packaging completed over roughly five hours. This
  release commit differs from its currently reviewed default head, whose workflow
  references missing helpers. A green historical run does not validate that head.

Our CMake target fixes and WiX 5 packaging already follow krotkeN's useful approach.
The main extra divergence was explicit Qt feature pruning (caused one failure),
custom source-built icon conversion (caused two failures including the hang), and
coupling every stage to a final verified artifact. Keep the now-working converters;
replacing them with Chocolatey binaries would add a new binary trust dependency.
Keep source-built Qt because the reviewed official SDK source still needs the
retained HSTS security fix; merely substituting its DLLs also changes the Qt
provider used by other libraries. See [build-performance.md](build-performance.md).

A Craft migration is now demonstrably feasible and could help future upstream
alignment. It does not resolve a remaining architecture/compiler blocker here:
our client already links. It would replace the working dependency closure,
require another source/security review and lose direct reuse of our vcpkg ABIs.
The shortest route to a baseline is therefore to reuse our dependencies, adopt
the evidenced two-line date fix, and use the port's reviewed WiX authoring
conversion as the comparison reference when isolating packaging errors.

## Minimal phase separation and next attempt

The existing build workflow is refactored, with no new distribution service:

1. Compile; retain compiled objects, executables,
   upstream source, test fixtures, dependencies and installer inputs in a three-day
   run-local checkpoint **before** executing any tests or MSI packaging.
2. A separate validation job verifies the checkpoint SHA-256 against the completed
   compile job's output, and checks compilation-input/patch identity, physical path, image,
   MSVC and SDK before reuse. It can be rerun without recompiling the application.
3. Copying to staging, upstream tests, installer generation and installation/runtime verification are
   separate script stages and workflow steps. All tests run so later failures are
   visible. A failed test step remains failed; packaging and verification may run
   for diagnosis. No `continue-on-error`, test exclusion or success-on-retry gate.
4. A diagnostic MSI is explicitly unverified. The verified bundle and attestation
   require both upstream tests and installer verification to pass. Public release
   publication remains disabled and requires the independent review and approval.

[Focused regression 47446476496](https://github.com/wicksense/nextcloud-desktop-arm64/actions/runs/47446476496)
passed on native Windows ARM64: original source returned 42 in Pacific time and
zero in UTC/Tokyo; patched source returned zero in all three. Cached Base setup
took 30.44 seconds, with source compilation forbidden; the whole job took 4m40s
including cache transfer/setup. No application GUI library was compiled.

The completed old client run retained logs, not its compiled executable. Its
expired runner filesystem cannot be recovered; dependency binaries are preserved.
One application recompilation will be needed to create the first checkpoint.
Thereafter rerun a failed validation job for transient failures. For a packaging
or verifier code fix, the existing diagnostic workflow accepts the completed manual
build run ID and its explicitly reviewed checkpoint SHA-256, and executes only
UpstreamTests, Package or PackageAndVerify. It checks the repository, default
branch, manual build workflow and successful compile job before downloading.
A compilation-input fingerprint permits packaging-only changes while rejecting
changes to source, compiler setup, flags, patches or library inputs; the original
compilation commit remains recorded. No diagnostic run emits a verified bundle.
This avoids recompiling the application just to fix an installer script.

The original/patched timezone probe passed before that compilation is triggered.
The evidence predicts resolution of the **known** date assertion because
it directly corrects the two inconsistent conversions. It does not predict that
27 unrun tests, WiX binding, complete payload deployment, installed startup or
physical Explorer/VFS/authentication tests will all pass. Those remain explicit
unknowns. Address each at its own stage using retained outputs. No release
approval, new maintenance features or additional dependency work is needed now.

## First checkpointed baseline result

[47447450596](https://github.com/wicksense/nextcloud-desktop-arm64/actions/runs/47447450596)
compiled the native client with all four patches, restored that checkpoint on a
fresh native runner without compilation, passed **104/104 upstream tests**
(487.86 seconds), and generated the MSI in 57 seconds. Cache restore took 4m02s;
application preparation/configuration/build took 20m35s. The retained compiled
checkpoint is 2.10 GB and its inner archive SHA-256 is
`5d805f4b594e7e7ec13f9d16f928c2c0c4bb1d2f09d96d0d1a7c04952abb41e1`.

Verification then failed before architecture/install probes because our checker
searched Qt6CoreConfigVersion.cmake for a literal version. That public file wraps
Qt6CoreConfigVersionImpl.cmake, which actually declares PACKAGE_VERSION. This is
an orchestration defect, not evidence that the installed Qt is wrong. The fix
checks the exact declaration in the implementation file **and** the file/product
version of the shipped Qt6Core.dll. No version constraint is waived. Only the
PackageAndVerify diagnostic will run next, using the retained checkpoint and
reviewed SHA-256; application and dependency compilation are forbidden there.

[Targeted verification 47453272432](https://github.com/wicksense/nextcloud-desktop-arm64/actions/runs/47453272432)
validated both the actual Qt DLL and package version as 6.11.2, then caught an
unused x64 `vcruntime140_1.dll` copied by our CRT wildcard. Offline extraction of
the actual MSI found 181 AA64 images plus that one AMD64 image. No other PE
imported or contained an ASCII/UTF-16 reference to it. Packaging now copies the
compiler's CRT files after deployment, verifies the compatibility DLL's Microsoft
signature, and omits only this exact file if it matches that source byte-for-byte
and is unreferenced. Required, modified or unexpected architecture files fail
closed. The independent architecture auditor remains unchanged. Five regression
tests and an offline check of all 181 remaining actual PE files passed. The
Microsoft [PE machine table](https://learn.microsoft.com/en-us/windows/win32/debug/pe-format)
and [Arm64EC documentation](https://learn.microsoft.com/en-us/windows/arm/arm64ec)
explain why an x64-view binary must not be accepted as classic ARM64 merely
because it is in a directory named ARM64. Another package-only check follows.

[47454957957](https://github.com/wicksense/nextcloud-desktop-arm64/actions/runs/47454957957)
confirmed the unused-CRT correction, Qt version, all **181 payload PE images**,
all **three embedded native custom-action binaries**, MSI architecture/version,
identity/update policy and standalone helper imports. Administrative extraction
then failed with Windows Installer error 1324 because the verifier supplied
`TARGETDIR` with a forward slash in `nc/extracted`. Normalize both extraction and
installation directory property values using .NET GetFullPath, as already used
successfully for the build work root. No installer action or validation is skipped.

## Working baseline achieved

[Installer-only run 47455807293](https://github.com/wicksense/nextcloud-desktop-arm64/actions/runs/47455807293)
passed in **4m16s**, reusing the original compiled checkpoint with no dependency or
application compilation. All 181 payload images and three embedded installer
binaries are AA64. Normal/delay imports, Qt/application/MSI versions, MSI identity,
update policy, standalone custom-action runtimes and cabinet byte comparisons
passed. Administrative extraction, clean installation and uninstallation each
returned 0. The installed console client printed its expected version; the GUI
started offscreen, wrote its version/platform log and processed IPC quit normally
with build plugin/QML paths cleared. The earlier 104/104 upstream tests apply to
these same compiled application inputs. No test or architecture failure was waived.

The MSI SHA-256 is
`954d433310ae315072dfe5814f63d70c011c9c74cef7a69859b2bc8670b5e7ff`.
The final packaging/verification commit is
`3689b9b15554826f5ad2660dea4d6c6262c9de83`; application compilation was performed
at `73111b9e51fc8757d4f39dec7ee9ab3dfd0070e1`, with identical compilation-input
fingerprint `272687d28eb5c527c2abbc8cf1c7363fd434a75447bbb1ef2627ba2f1e43ee80`.
The tested image was 20261127.230.1, native ARM64 MSVC 14.52.37025 and Windows SDK
10.0.26100.0. The three later installer-only attempts took approximately 3–5 minutes
each; none rebuilt the application or Qt. Keep this baseline and stop full retries.

Remaining work is independent security/license/dependency review, physical-device
and live isolated-server validation, upgrade testing, and exercising the existing
combined SBOM/source/provenance/attestation path. Those are not claims established
by the installed-client smoke test. The MSI remains an unsigned CI test candidate;
no GitHub Release was published and releaseApproved remains false.
