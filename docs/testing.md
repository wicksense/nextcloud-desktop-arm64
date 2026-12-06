# Testing and release evidence

## What has actually run

The development host is Linux x64. The frozen Qt 6.11.3 candidate from
[run 47613580097](https://github.com/wicksense/nextcloud-desktop-arm64/actions/runs/47613580097)
passed native compilation, all 104 CTest executables, MSI/runtime/installer
verification, combined SBOM/source/provenance generation and separate final
attestation 77017565. The [exact handoff](audit/final-candidate-47613580097.md) and
[receipt](audit/candidate-47613580097.json) identify the only MSI intended for
forthcoming physical evaluation, with all hashes and verification limits.

Complete raw output records 1,623 passing QtTest rows, 18 upstream internal skips
and 34 upstream expected-failure records, with no failed/blacklisted rows or XPASS;
two CMocka executables add 10 passing tests. The legacy cipher suite passes all
13 original plus 44 regression rows without skips/expected failures. Two JUnit
outputs exceed 10 MiB; the complete preserved diagnostic LastTest.log retains
their missing outcomes. Physical-device and live-server tests remain unperformed.
All 75 current portable regressions passed locally during handoff. No production
or release approval follows from these results; implementation is frozen.

### Historical Qt 6.11.2 development evidence

The following table records earlier development runs, not the frozen candidate.
Current finding status is in [audit/remediation.md](audit/remediation.md).

| Check | Result |
| --- | --- |
| Portable Python regression suite | 43 tests passed locally on 2026-12-05, including all 24 actual vcpkg completion records, exact identity rejection, archive/attestation boundaries and PE mitigation applicability. Required portable CI also passed in PR #3. |
| PowerShell script parsing | Passed using official PowerShell 7.7.0 |
| MSI inspection C# compilation | Passed; Windows API execution not performed |
| Workflow YAML parsing and actionlint 1.7.12 | Passed |
| All four Nextcloud patches on official 35.0.5 | Applied cleanly; `git diff --check` passed |
| Qt source archive SHA-512 and HSTS patch context | Matched pinned recipe; patch check passed |
| Official fetch script | Retrieved tag, verified pinned commit and source version |
| Live read-only maintenance discovery | Found 35.0.5; no newer candidate or official ARM64 artifact observed |
| Windows dependency-plan dry run | Blocked by Linux host / Windows-only tool checks; no unsupported-platform gate was bypassed |
| Native-platform preflight and repeated patch rejection | Correctly failed on Linux and on an already-patched checkout |
| First public native CI dependency build | Qt 6.11.2 base/tools/SVG/shader tools, OpenSSL, ICU and KArchive built; Qt Declarative failed at a 263-character generated object path. A short physical runner-temp path is used for the retry. [Run](https://github.com/wicksense/nextcloud-desktop-arm64/actions/runs/47324164994) |
| Complete source dependency graph | All 38 packages compiled in the original cold retry; staged builds persisted the complete graph across failures |
| Fresh-runner initial binary cache | All 38 packages restored with source compilation forbidden; transfer/verification 266.06 seconds, vcpkg 39.01 seconds. [Run](https://github.com/wicksense/nextcloud-desktop-arm64/actions/runs/47414027168). The corrected Qt feature graph requires a new measurement. |
| Native source-built SVG renderer | Synthetic PNG smoke passed; real upstream SVG smoke and client CMake configuration subsequently passed |
| Client compilation retry | Passed icon generation and over 550 build tasks; failed at missing Qt session-management API. Qt features corrected; no application logic patch. [Run](https://github.com/wicksense/nextcloud-desktop-arm64/actions/runs/47419226205) |
| Corrected source graph and Qt feature gate | Base, icons, QML, remaining dependencies and cache-only warm gate all passed; required session-management/OpenGL API compiled and linked natively. [Run](https://github.com/wicksense/nextcloud-desktop-arm64/actions/runs/47423275878) |
| Corrected cache-only installation | All 38 required packages installed with compilation forbidden; 145.45s transfer + 75.20s preparation/install/preflight = 3m41s. 50 cached ABIs include 12 superseded Qt variants; they are not 50 installed packages. |
| Complete native client compilation | **Passed** again with all four patches in [baseline 47447450596](https://github.com/wicksense/nextcloud-desktop-arm64/actions/runs/47447450596). Compile-stage preparation/configuration/build: 20m35s; native Ninja invocation about 18m. |
| Upstream CTest | **104/104 registered executables passed** in baseline 47447450596; 487.86 seconds. There were no CTest-level skipped/disabled executables, but QtTest contains internal skips; inspect retained logs before claiming individual scenarios passed. DateFieldBackendTest and SyncCfApiTest passed. The original failure remains recorded; no failure waived. |
| Focused date-boundary causal regression | [47446476496](https://github.com/wicksense/nextcloud-desktop-arm64/actions/runs/47446476496) passed: official source fails in Pacific time; the two-line correction passes in Pacific/UTC/Tokyo. Cached Qt Base; no GUI/application compilation. This does not establish full upstream CTest success. |
| Native installer helper diagnostic | AA64 compilation and system-only import audit passed in run 47443332321; not an MSI installation test |
| MSI creation | **Passed** in baseline 47447450596, 57 seconds. The MSI is retained as unverified; no release published. |
| MSI verification | Stopped before PE/install tests: the checker searched Qt6CoreConfigVersion.cmake, which delegates the version to Qt6CoreConfigVersionImpl.cmake. Corrected to validate the exact package version and actual shipped Qt6Core.dll file/product version. Targeted 47453272432 passed Qt version checks, then rejected an unused x64 compatibility CRT. 47454957957 passed the corrected Qt check, all 181 payload images and three embedded custom actions. Administrative extraction stopped with error 1324 because our verifier supplied a forward-slash directory property. 47455807293 then passed all extraction/install/startup/uninstall checks after normalizing path arguments. |
| Compiled checkpoint restore | **Passed** on a fresh native runner, including digest, compilation-input, image, SDK and compiler checks; staging and all 104 tests ran with no recompilation. |
| Installed application startup, runtime imports and MSI execution | **Passed** in [47455807293](https://github.com/wicksense/nextcloud-desktop-arm64/actions/runs/47455807293): 181 payload and three embedded images all AA64; normal/delay imports present; clean install, console version, offscreen GUI startup and normal IPC quit, uninstall. MSI extraction/install/uninstall each returned 0. |
| Live isolated sync integration and physical device tests | **Not performed** |

The verifier's existence does not mean its Windows checks have passed. An ARM64
MSI has been produced and passed the hosted installation/startup checks. Physical
device and live-sync validation remain incomplete. Update this record with run URLs,
source/patch hashes, test reports, image/toolchain identity and device evidence
when actual tests complete. Third-party fork test claims are not our test results.

Use **Diagnose upstream ARM64 test** for a specific original upstream test target.
It uses the approved sources and cached dependencies, compiles only that target
and the installer helper, and writes detailed QtTest output to a file. It cannot
produce a verified installer. Normal CTest failures also trigger a diagnostic
rerun where a matching executable exists; the original failure still fails the
build even if that rerun passes. Test environment/timezone and temporary CTest
logs are retained, so a future failure need not require a blind full rebuild.

## Reusing compiled outputs

The candidate workflow now runs the existing `All` phase on one native runner:
compilation, staging, every upstream test, MSI packaging, installed-runtime
verification and complete evidence generation. A stage failure stops this path;
no verified bundle is uploaded or attested. Logs are always retained, and an MSI
already generated before a failure may be uploaded only as **unverified** diagnosis.
The separate final attestation job requires the build job to succeed.

Compiled workspace archiving and restoration are not candidate prerequisites.
The compilation-identity JSON is still generated and checked by each stage; it
is metadata, not a workspace archive. Installer verification hides the dependency
tree and clears build-related runtime paths before exercising the installed client.
These hosted tests do not replace the physical-device checklist below.

For explicit debugging only, the diagnostic workflow retains `checkpoint_probe`
(default false) and `checkpoint_run`/`checkpoint_stage` for previously sealed
checkpoints. The local `checkpoint.py archive` command also remains available;
its output alone is not a trusted restorable checkpoint. Restore still requires
an independently attested manifest, exact source/compiler/configuration identities,
artifact digests and safe extraction. Current Windows archive probing is **not
validated**: run 47578418857 rejected Windows-style symbolic-link targets after
archive creation. No archive repair or new mechanism is required for the candidate.
Historical successful restore tests apply to their original artifacts, not to this
new archive backend. See [remediation.md](audit/remediation.md) for that distinction.

Individual stages can still be invoked in a matching live compilation workspace:

```powershell
./scripts/run-build-stage.ps1 -WorkDir D:/a/_temp/nc -Stage InstallToStage
./scripts/run-build-stage.ps1 -WorkDir D:/a/_temp/nc -Stage UpstreamTests
./scripts/run-build-stage.ps1 -WorkDir D:/a/_temp/nc -Stage Package
./scripts/run-build-stage.ps1 -WorkDir D:/a/_temp/nc -Stage Verify
```

Complete SBOM/source/provenance validation and final attestation passed in frozen
candidate 47613580097 and remain mandatory for any future candidate. Dependency and
candidate artifacts retain 90 days; retention is not a permanent backup or source
offer.

The diagnostic workflow's `date_boundary_probe=true` option compiles only the
actual date backend with cached Qt Core, on official and then patched source.
Original failure in Pacific time must reproduce; patched results must pass in
Pacific, UTC and Tokyo. It restores the original timezone in `finally`. This
focused regression does not replace upstream CTest.

## Automated pipeline gates

The Python suite checks PE bounds, actual header architecture, both ordinary and
delay imports, missing dependencies, ARM64X exception handling, strict stable-release
selection, immutable Action references, patch hashes and the application-code
boundary. `scripts/test-syntax.ps1` parses all PowerShell and compiles the native
MSI API wrapper. Run these locally with:

```text
python -m unittest discover -s tests -v
pwsh -NoProfile -File scripts/test-syntax.ps1
actionlint .github/workflows/*.yml
```

Windows CI then requires a native ARM64 process/compiler, successful source builds,
all available upstream CTest tests (zero tests is an error), expected main/CLI/shell/
CfApi components, AA64 PE headers, app-local/system dependency resolution including
delay imports, Microsoft signatures on any allowed ARM64X CRT, executable/Qt/MSI
version agreement, disabled updater, ARM64 MSI template, native embedded custom
actions, and byte-identical extraction of every harvested file. A clean install,
console loader/version probe, ten-second GUI survival with isolated
configuration and software/offscreen rendering, startup-log verification,
IPC-driven graceful termination of the primary instance, and uninstall follow.
The headless platform plugin is explicitly deployed; liveness alone is insufficient
because a Qt startup error dialog can also leave a process alive.

Run the Windows build/verifier only on a disposable VM or runner: it installs and
uninstalls this product. The revised MSI has a distinct unofficial upgrade
identity and blocks detected official/legacy clients; final MSI authoring and hosted
installation checks passed. Blocking with a real official client still needs
physical evaluation. The historical MSI used upstream's upgrade identity.
Do not run automated install/uninstall tests on a daily-use laptop with an
existing account. No tests are marked optional just to
obtain an artifact. Diagnostics are uploaded even on failure.

Import checks do not exercise all dynamically loaded DLLs or COM classes. Offscreen
startup is not evidence of normal tray rendering, GPU acceleration or Explorer
activation. Tests that upstream does not register for this platform are not silently
counted as passed. Release reviewers must inspect the actual CTest list/report.

## Opt-in isolated-server integration

Use an isolated Nextcloud instance with synthetic data, a dedicated unprivileged
user and an app password. Provision it independently from the client (for example
an official server container in a disposable VM); record the server image digest,
version, database and configuration. This repository does not select an unverified
container tag or start a publicly exposed test server. Provide a normally trusted
HTTPS endpoint; no `--trust`, certificate validation override or self-signed root
installation is used.

```powershell
$env:NC_TEST_USER = 'disposable-test-user'
# Supply NC_TEST_PASSWORD through a protected local environment/secret manager.
python scripts/test-sync.py --client C:/verified/nextcloudcmd.exe `
  --url https://isolated-test.example.invalid `
  --acknowledge-isolated-test-server
Remove-Item Env:NC_TEST_PASSWORD
```

The test creates one GUID-named remote folder, uses an isolated local profile,
checks 8 MiB upload, remote download, modification and deletions, then deletes
only its own remote folder. Credentials go to the subprocess environment rather
than its command line. Captured client output is not printed. Failures are not
suppressed. Confirm account isolation before using this destructive synthetic
test. It has **not been run** here. GUI OAuth, credentials, VFS and Explorer require
the manual procedure below.

## Physical Windows ARM64 checklist

Record tester/date, device and Windows build, installer/hash, originating workflow,
upstream commit, old client version/architecture, test-server version, test account
scope and pass/fail evidence for every row. Use expendable data first and preserve
an independent backup. Redact tokens and real filenames from shared logs.

- [ ] Verify installer ZIP attestation/hashes and all required evidence.
- [ ] Record the exact MSI SHA-256 and candidate workflow/commit before testing.
      Use a disposable Windows ARM64 VM first. The historical installer is not
      the candidate for the new identity/Qt/security checks.
- [ ] With the official x64 client installed, verify the candidate refuses
      installation without removing or changing it. Repeat for a legacy NSIS
      client if used. Record installed products, processes and shell state.
- [ ] Clean install without trusting a new root certificate; verify process is ARM64.
- [ ] Uninstall; check Explorer/COM/registry cleanup and preservation of user data.
- [ ] Reinstall; authenticate in the browser, including MFA/app password flows used
      by the deployment; confirm credentials survive restart without plaintext storage.
- [ ] Confirm TLS rejects an invalid certificate on a dedicated negative-test server.
- [ ] Upload/download synthetic files; compare SHA-256, timestamps and permissions.
- [ ] Modify locally/remotely; delete locally/remotely; confirm intended trash behavior.
- [ ] Create simultaneous edits/conflicts; inspect both preserved versions.
- [ ] Sync large files (including >4 GiB) and many small files; compare hashes.
- [ ] Select/deselect remote folders and restart; check excluded data remains excluded.
- [ ] Enable virtual files; confirm CfApi placeholders, hydration, dehydration,
      pinned availability, disk usage and offline access behavior.
- [ ] Inspect native Explorer overlays, context menu, thumbnails, custom states,
      navigation pane and shell restart behavior; check for Explorer crashes.
- [ ] Check tray icon/menu, notification and high-DPI/multi-monitor rendering.
- [ ] Restart the app and Windows; confirm account/configuration/VFS continuity.
- [ ] Interrupt network during upload/download, resume and compare final hashes.
- [ ] Test explicit migration in a disposable ARM64 VM: quit the official x64
      client, record account/settings/sync-journal/VFS state, uninstall it manually,
      restart Explorer or Windows to unload its shell DLLs, then install ARM64.
      Confirm profile/credentials/paths, placeholder identity, pinned files and
      hydration survive, with no duplicate sync or unexpected uploads/deletions.
      Do not describe this as an automatic in-place MSI upgrade.
- [ ] Test the reverse switch by explicitly uninstalling this ARM64 client before
      installing the official client. Its MSI cannot know the unofficial upgrade
      identity; concurrent installation remains unsupported.
- [ ] Upgrade a previous local ARM64 build; test rollback using retained installer.
- [ ] Confirm no built-in updater can download/launch an x64 replacement.
- [ ] Review Accessibility, antivirus/enterprise policy and unsigned-installer warnings.

None of these manual boxes is checked by default. A candidate is not approved
for publication merely because compilation or portable tests pass.

Keep a redacted device record with each row's result, Windows/device/server
versions, exact installer digest, observed limitations and relevant logs. A
publication approval record must identify these exact bytes. Unperformed tests
remain unperformed; a hosted offscreen smoke cannot stand in for these checks.

CTest now runs all registered tests with a timeout for each. Any failure still
fails the workflow and prevents the verified bundle; installer steps can continue
for diagnosis. Application/test-input changes require the full suite to pass.
Packaging-only fixes reuse the reviewed compilation and its test evidence. No
failing test is silently skipped or treated as passed.
