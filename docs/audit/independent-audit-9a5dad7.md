# Independent security, correctness and maintainability audit: Nextcloud Desktop for native Windows ARM64

| | |
|---|---|
| Repository | `wicksense/nextcloud-desktop-arm64` (public) |
| Audited commit | `9a5dad799f570918155b778858c87db3671e08e1` on `main` |
| Installer examined | `Nextcloud-35.0.5-Unofficial-arm64.msi`, 69,929,693 bytes, SHA-256 `954d433310ae315072dfe5814f63d70c011c9c74cef7a69859b2bc8670b5e7ff`, package code `{50C83E60-C279-40B1-9A63-66799F7E2AFC}`, from the `upstream-test-diagnostics` artifact of run 47455807293 |
| Upstream release | Nextcloud Desktop `v35.0.5`, commit `ff17eae15133515d7bf9031f47cc6be271b140ca` |
| Audit date | 2026-12-05 |
| Auditor | Claude (Opus 5.5) in Claude Code, working read-only from an isolated clone |

## 1. Verdict

**I found no evidence of malicious modification, but the current MSI is not yet suitable as the sync client for sensitive data on a production laptop, and the repository is not ready for public distribution.**

The application that this repository builds is the signed upstream `v35.0.5` tag compiled with three build-system patches, a two-line time-zone correction in the file-details date picker, and the Qt HSTS fix that Nextcloud's own Windows build already carries. I found no change to the code that handles authentication, credential storage, TLS validation, server communication, upload and download, deletion, conflict resolution or the sync journal, and the build introduces no new network destination. Much of the engineering is careful. Every downloaded input is pinned and hash-verified, patches are applied strictly against a hash manifest, and the packaging stage refuses a compiled checkpoint whose compilation inputs differ from the current checkout. The publication script will not release anything without an approved source lock, a protected environment and a verified build attestation. My own parser confirmed that all 181 PE images in the MSI are native ARM64 with ASLR, high-entropy ASLR and DEP enabled, and that they import only Windows system libraries or each other. I also confirmed that the MSI matches the checksum published in the README.

That is not yet enough to trust this particular MSI with irreplaceable research files, for three reasons.

- **Untested data-protection behaviour.** So far, this behaviour has been exercised only by upstream's unit and integration tests on a hosted runner and by a short start-and-quit smoke test with no visible display. Nobody has synchronised real files with a real server or used files-on-demand in Explorer on a physical device. Nobody has upgraded an existing official x64 installation either, although this MSI will replace one automatically because it reuses the official upgrade code.
- **Dependency provenance.** 38 of the 50 dependency packages linked into the MSI, OpenSSL and SQLite among them, were produced by dependency runs that failed and were then admitted through a hand-edited exception list. There is also no signed provenance, SBOM or retained corresponding source for the tested MSI, and its key evidence expires on 2026-12-07.
- **Controls that GitHub does not enforce.** Every control meant to stop unreviewed code from reaching a release is defined in files that the same account can change in a single push. GitHub enforces no branch protection, no release environment and no commit signing.

None of these is an exploitable vulnerability in the client itself. Together, though, they mean that confidence in this MSI rests on one day of unreviewed automated work and on evidence that is about to disappear.

I would therefore treat the current MSI as an evaluation build, for use on a non-production device or with a disposable account against a test server. I would not install it on the production laptop until two conditions are met. First, a clean rebuild of every dependency from source on Qt 6.11.3 or later must have produced an attested bundle in a single successful run. Second, the device test plan in §12 must have passed, including migration from the official x64 client and uninstallation. Public distribution additionally requires the GitHub-side controls in F-01 and F-07, corrected attestation and download instructions, and durable retention of corresponding source.

## 2. Scope, method and limitations

### 2.1 What was examined

I reviewed commit `9a5dad7` in an isolated clone so that ongoing development could not interfere with the evidence. The repository holds 69 tracked files:

- eight GitHub Actions workflows
- 24 PowerShell, Python and C# scripts
- five patches with a hash manifest
- a local JavaScript action
- three small C++ helper tools
- three Python test modules
- ten Markdown documents

Its history consists of 33 commits, all dated 2026-12-04 and none signed.

Beyond the repository, I examined the following sources:

- **Upstream code.** The upstream `nextcloud/desktop` repository at the pinned commit, a clone of KDE Craft's blueprints, both pinned vcpkg registry commits, and Qt's `qhsts.cpp` at v6.11.2 and v6.11.3.
- **Tooling and release information.** The five WiX NuGet packages and Nextcloud's official download index.
- **GitHub metadata.** The repository, Actions, environment and workflow-run metadata.
- **Build artifacts.** The artifacts of build-and-test run 47447450596 and packaging run 47455807293. These include the MSI itself, its WiX sources, the JUnit test report, the build log, the vcpkg status database, the cache-restore record and the Windows Installer logs.

### 2.2 Method

The brief asked for parallel independent reviewers whose findings would then be cross-checked. I launched seven, covering application changes, dependencies, CI/CD, installer security, provenance, testing and maintainability. All seven were stopped by an account usage limit before they reported. I treated their partial notes as unverified leads only, and I re-derived every finding in this report from primary evidence myself. This report therefore reflects one reviewer's independent verification rather than several reviewers checking one another. That is a real departure from the requested method, and a second reviewer would still add value.

Wherever the brief called for evidence, I produced it independently rather than trusting the repository's own checks:

- I parsed every PE image in the extracted MSI with my own parser rather than the repository's `pe_audit.py`.
- I recomputed the hash of every pinned download and compared it with the digests published by GitHub and NuGet.
- I applied the patches to a clean upstream checkout and diffed the result.
- I compared the HSTS patch with Craft's copy byte for byte.
- I diffed both community ports against their upstream bases.
- I read the cache, checkpoint and publication code paths line by line rather than relying on their documentation.

### 2.3 Constraints observed

In keeping with the brief, I took no action that could change the repository, its infrastructure or anyone's machine:

- I changed no implementation file and no repository setting.
- I triggered no workflow and published nothing.
- I did not install the MSI anywhere.
- I executed none of the repository's scripts.
- I accessed no credentials. GitHub data was read through the existing CLI authentication without displaying tokens.

Downloaded artifacts were handled as untrusted data in separate directories. The only file this audit adds is this report, which is not committed.

### 2.4 Limitations

The brief I received ends at the heading of its §8. I therefore covered CI/CD security (§9 of this report) using my own scope, and I did not see any requirement written after that heading.

Several things could not be verified from where I worked, and I have not assumed that any of them passed:

- The owning account's two-factor authentication and token hygiene.
- The integrity of GitHub's hosted runner images.
- Whether Microsoft's compiler, SDK and runtime binaries, and WiX's prebuilt native binaries, correspond to their sources.
- The NuGet signer chain. The pipeline checks it with `dotnet nuget verify --all`, but I did not extract and validate it myself.
- The cryptographic validity of the Authenticode signatures on the Microsoft DLLs. I confirmed that the signatures are present but did not validate their chains.
- The WiX custom-action binaries stored in the MSI's binary table. I did not parse them myself; the pipeline inspects them.
- Any dynamic behaviour on Windows, since I could not run the client.
- Known vulnerabilities in the 28 dependency ports other than Qt and OpenSSL.
- A binary comparison with the official x64 release.
- The behaviour of `check-upstream.yml`, which has never run.
- The contents of the 2.1 GB compiled-checkpoint artifact. I identified it by its logged hash and metadata but did not download it.

## 3. Summary of findings

Severity is defined as follows:

- **High:** undermines the trust model on which other controls depend.
- **Medium:** a significant gap that should be closed before relying on the MSI for sensitive data or distributing it.
- **Low:** a hardening, hygiene or correctness issue with limited direct impact.
- **Info:** an observation that needs no immediate action.

| ID | Severity | Finding | Matters most for |
|---|---|---|---|
| F-01 | High | GitHub enforces none of the controls the release design depends on | Distribution |
| F-02 | Medium | Behaviour that protects data is untested beyond hosted unit tests and a smoke test | Personal use |
| F-03 | Medium | 38 of 50 dependency binaries come from failed runs admitted by a hand-edited exception list | Both |
| F-04 | Medium | The dependency cache turns one compromised producer run into silent, persistent reuse | Both |
| F-05 | Medium | The tested MSI has no bundle, SBOM, attestation or durable source, yet the README tells the public to install it | Distribution and licensing |
| F-06 | Low | Qt 6.11.2 lacks the security fixes in 6.11.3, though they are barely reachable by default | Both |
| F-07 | Low | A tag named `main` would satisfy every default-branch gate | Distribution |
| F-08 | Low | Attestations do not distinguish approved builds from candidate builds | Distribution |
| F-09 | Low | Test, development and debugging components ship in the MSI | Both |
| F-10 | Low | 42 images lack Control Flow Guard, including all three Explorer shell extensions | Both |
| F-11 | Low | The installer presents itself as the official product and replaces it in both directions | Both |
| F-12 | Low | WiX authoring is rewritten by unchecked string replacements outside the patch register | Maintainability |
| F-13 | Low | Candidate pull-request automation is likely to fail and then rebuild daily | Maintainability |
| F-14 | Low | Several README statements are inaccurate | Distribution |
| F-15 | Info | Builds triggered by a finished dependency run use the newest `main`, not the producer's commit | Provenance |
| F-16 | Info | Runner build paths are embedded in the binaries | None |
| F-17 | Info | OpenSSL reads configuration from admin-only default locations | None |

## 4. Detailed findings

### F-01 (High): GitHub enforces none of the controls the release design depends on

**Evidence.** At audit time, the GitHub API showed that none of GitHub's own enforcement features were in use:

- **`main` branch:** no branch protection and no rulesets.
- **Environments, secrets and variables:** none.
- **Tags and releases:** none.
- **Actions policy:** all actions allowed, with SHA pinning not enforced (`allowed_actions: all`, `sha_pinning_required: false`). The default workflow token was read-only, Actions could not create or approve pull requests, and first-time contributors needed approval to run workflows.
- **Commits:** all 33 unsigned.

On paper, the publication path is well designed. `publish-approved.yml` runs in `environment: release`, and `scripts/publish.py` refuses to publish unless all of the following hold:

- `config/versions.json` sets `releaseApproved: true`.
- The `release` environment exists with required reviewers and self-review prevention.
- The source run was a successful `workflow_dispatch` of `build-arm64.yml` on the default branch at the current head.
- `gh attestation verify --signer-workflow` succeeds.
- The bundle's source lock equals the approved lock.

**Impact.** No GitHub rule protects `main`, so every one of those conditions is enforced only by code and configuration that the same writer controls. Anyone able to push to `main` could complete a release with no review that GitHub itself enforces. That includes the owner, an automated agent working with the owner's credentials, and anyone who obtains a token with write access. Such a person could:

- set `releaseApproved`
- relax `publish.py`
- create the `release` environment without reviewers (GitHub creates a referenced environment with no protection rules if it does not already exist)
- publish

The repository's documents describe a design in which publication needs both a reviewed approval and an independent protected environment, but today it needs only push access. Likewise, the consistent SHA pinning of actions is a convention rather than an enforced policy. For personal use, this means the MSI is only as trustworthy as one account and the agent that wrote the code. For public distribution, it is the most important gap.

**Recommendation.** Before any release, make these changes in GitHub's settings. (I made none of them, because the brief forbids it.)

- Create the `release` environment with at least one required reviewer who, where possible, is not the author. Enable self-review prevention and restrict deployments to `main`.
- Add a ruleset on `main` that requires pull requests, the `validate.yml` checks and signed commits, and that blocks force-pushes and deletion.
- Add a tag ruleset that restricts tag creation, which also closes F-07.
- Restrict allowed actions to GitHub-owned actions or an explicit list, and enable SHA-pinning enforcement.
- Confirm that two-factor authentication is enabled on the owning account.

### F-02 (Medium): Behaviour that protects data is untested beyond hosted unit tests and a smoke test

**Evidence: what the tests cover.** Run 47447450596 ran upstream's test suite with `ctest --no-tests=error`, a 300-second timeout and no exclusions, on a hosted `windows-11-arm` runner (image 20261127.230.1). Its JUnit report records 104 tests, none of them failed, disabled or skipped.

The suite is substantial and genuinely relevant:

- It includes `SyncEngineTest`, `SyncMoveTest`, `SyncDeleteTest`, `SyncConflictTest`, `SyncJournalDBTest`, `ChunkingNgTest`, `PermissionsTest`, `LockFileTest` and both client-side encryption tests.
- `SyncCfApiTest` ran for 101.6 seconds and `CfApiShellExtensionsIPCTest` for 3.6 seconds.

These results are good evidence that the sync engine and the Cloud Files API integration work natively on ARM64 Windows 11 against upstream's in-process fake server.

**Evidence: two qualifications.**

1. **Skipped test functions cannot be fully counted.** CTest's JUnit writer truncates each test's output after 1 KiB, so only 28 of the 104 test executables retain their QTest totals. Those record 183 passing and 2 skipped functions: `TestChecksumValidator::testMd5Calc` and `testSha1Calc`, which skipped because `md5sum` and `sha1sum` were missing. A third skip in `AdvancedSettingsTest` was truncated. Upstream has 47 `QSKIP` sites, and the retained evidence cannot show how many functions they skipped in the other 76 executables.
2. **The installer smoke test is narrow.** `scripts/verify-build.ps1` installs into a temporary work directory rather than Program Files (line 108). It then starts the GUI on Qt's offscreen platform with an empty profile, shuts it down over the single-instance IPC channel with `--quit`, and uninstalls. The pipeline's own evidence file records `physicalDevice = 'not performed'` and `liveSync = 'not performed'` (line 146).

**Impact.** For irreplaceable research files, the dominant risk is not compromise but loss or corruption by a misbehaving sync client. The riskiest moments are migrations and first syncs. None of the following has yet been exercised:

- login through the browser-based login flow
- credential storage in Windows Credential Manager through QtKeychain
- synchronisation against a real server
- files-on-demand placeholders, hydration and pinning through Explorer on a physical device
- COM activation of the context-menu and overlay extensions inside `explorer.exe`
- an in-place upgrade from an existing official x64 installation with its configuration, sync journal and placeholder folder, which this MSI performs automatically (see F-11)
- reinstalling x64 over ARM64
- uninstallation that preserves local data
- sleep, resume and network changes

Experience with the official x64 client does not transfer automatically, because this build uses a different toolchain and different dependency builds from Nextcloud's Craft-based releases.

**Recommendation.** Before production use, run the written test plan in §12 on a physical Snapdragon device against a disposable server or account. Keep an independent backup of the data during the first weeks of use. In future runs, retain complete test output so that skips can be counted rather than inferred. This can be done either by raising `ctest --test-output-size-passed` and `--test-output-size-failed` or by keeping per-test QTest XML logs.

### F-03 (Medium): 38 of 50 dependency binaries come from failed runs admitted by a hand-edited exception list

**Evidence.** The cache-restore record of build run 47447450596 lists 50 binary packages and 77 source archives. Only 12 binary packages came from producer run 47423275878 at commit `7b99ddc`, which succeeded. They are the Qt modules, KArchive, KDSingleApplication and QtKeychain.

The other 38 came from three runs of the same workflow that concluded in failure at earlier commits:

- 47393269373 at `69ac9a4`
- 47394950947 at `728fa92`
- 47397920938 at `8abcd99`

Those 38 include OpenSSL 3.5.10, SQLite 3.54.1, zlib, ICU, FreeType, HarfBuzz, libpng, libjpeg-turbo, PCRE2, Brotli, zstd and liblzma.

Three mechanisms admit them:

- the `legacySnapshots` list in `config/cache.json` (from line 17)
- two extra `compatibleNamespaces` in the same file (line 11)
- `producer_boundary` in `scripts/dependency-cache.py` (lines 100–111)

`producer_boundary` accepts any run whose job names match the expected layout and whose `cache-producer-v2` job succeeded. That job is the first job in `build-dependencies.yml` (lines 22–28) and does nothing except print a message. Its success shows only that the run used the v2 job layout, not that any package job succeeded, and the run's overall conclusion is never consulted.

I confirmed that the vcpkg registry commit, the Qt recipe tree, the vcpkg tool hash and the triplet were identical at all four commits. vcpkg's ABI hashes and the restore-time checks of each package's `CONTROL` `Abi` and `Architecture` fields make a technically incompatible package unlikely.

**Impact.** The MSI's most security-critical native code was built by runs that the project's own pipeline did not consider successful, at commits other than the audited one. It was accepted only because a hand-edited list says so. I found nothing suggesting tampering. Even so, release inputs are not guaranteed to come only from successful runs at reviewed commits, and the build environments of those runs cannot be re-examined later.

**Recommendation.** For any build intended for real use, rebuild every dependency from source, either in one successful producer run at the release commit or within the release run itself. Then delete `legacySnapshots` and the extra namespaces. Change `producer_boundary` so that it requires both a successful run conclusion and a final marker job that `needs` every package job.

### F-04 (Medium): The dependency cache turns one compromised producer run into silent, persistent reuse

**Evidence: the upload token reaches the build process tree.** Dependency packages are built inside a local JavaScript action, `tools/dependency-build`. Its `main.js` starts Python with `env: process.env` (line 13).

`ACTIONS_RUNTIME_TOKEN` is the credential that authorises artifact uploads. GitHub gives it to action steps but not to ordinary `run:` steps. This design therefore deliberately forwards it into `scripts/dependency-cache.py`, which in turn runs PowerShell with the full inherited environment (line 302). The script later uploads packages by running the pinned `actions/upload-artifact` code itself.

vcpkg on Windows builds ports in a clean environment whose allowlist excludes `ACTIONS_RUNTIME_TOKEN` and `GH_TOKEN`, and the repository does not set `VCPKG_KEEP_ENV_VARS`. Port builds therefore do not inherit the token directly. However, they run as the same Windows user as the processes that do hold it, and a process can read the environment block of another process owned by the same user. The allowlist is therefore not a security boundary.

**Evidence: how consumers select packages.** Restoration works as follows:

- It searches only the most recent page of 100 producer runs (`max_pages=1`, line 195).
- For each ABI hash, it takes the artifact from the newest trusted run.
- It verifies the artifact digest that GitHub reports (lines 218–232).
- It checks that the zip has a single expected member and valid `CONTROL` fields.

Artifacts live for 30 days.

**Impact.** Any code execution inside a producer run can emit packages for any ABI, not only the one being built. Possible routes include:

- a compromised build tool
- a compromised runner
- a malicious workflow change on `main`
- a dependency release that is itself malicious, as happened with xz-utils in 2024

Every later consumer build will then restore those packages silently for up to 30 days without rebuilding them. The digest check binds an artifact to what GitHub stored, not to what its source should have produced. A later honest producer run displaces a poisoned package only if it happens to rebuild that exact ABI.

The cache is the largest and most security-sensitive part of the repository, and it exists only to save compile time.

**Recommendation.** Keep the cache for development builds, but do not let release builds depend on it:

- For releases, either rebuild from source in the release run, or attest each package in the producer with `actions/attest-build-provenance` and verify the attestation's workflow, ref and commit at restore time.
- Run the build in `run:` steps and upload with the official upload action in a separate step, so that the runtime token never enters the build process tree.
- Select runs explicitly and deterministically instead of taking the newest within the first page.

### F-05 (Medium): The tested MSI has no bundle, SBOM, attestation or durable source, yet the README tells the public to install it

**Evidence: how the MSI was produced.** The tested MSI came from the diagnostic workflow `diagnose-test.yml`, in run 47455807293 at `3689b9b`. That run repackaged the compiled checkpoint of run 47447450596 at `73111b9`.

In the earlier build run, the validation job failed at its verification step, before the packaging fixes were made, so the evidence and attestation jobs were skipped. As a result, no combined bundle of SBOMs, corresponding source and provenance exists for this MSI, and neither does a GitHub attestation. README lines 127–128 acknowledge this.

**Evidence: retention.** The artifacts behind the MSI expire soon:

- **The compiled checkpoint**, which README lines 214–215 cite as holding the tested MSI's source inputs, is retained for only three days (`build-arm64.yml` line 90) and expires on 2026-12-07. I did not download it, so I could not confirm what it contains.
- **The diagnostics** expire on 2026-12-19.
- **The cached dependency packages and source archives** expire around 2027-01-03.

**Evidence: public instructions.** README lines 106–125 and the installation section instruct readers to download this artifact and install it with `msiexec`. The repository is public, and anyone signed in to GitHub can download artifacts from a public repository.

**Impact.** No GitHub release exists, but the MSI is in practice being offered to the public. This has three consequences:

- **Licensing.** Nextcloud Desktop is licensed under GPL-2.0-or-later, and Qt is offered under LGPL-3.0, with a patched `qtbase` in this build. Distributing binaries therefore carries obligations to provide corresponding source, which artifacts that expire cannot meet durably.
- **Reconstruction.** Once the checkpoint expires, nobody, the owner included, will be able to reconstruct from retained evidence the exact source and dependency tree behind the MSI.
- **Verification.** Users can only compare the MSI with a checksum published by the same party.

**Recommendation.** Until a complete, attested bundle exists, either remove the download-and-install instructions or mark them clearly as an unsupported evaluation build. Preserve the build's corresponding source durably and link it from the README. It should include:

- the upstream tree at `ff17eae`
- the patches
- the vcpkg registry at `a7ec817`, with the qtbase overlay and HSTS patch
- the 77 restored source archives
- the WiX authoring

For the next build, produce the bundle and the attestation in a single successful `build-arm64.yml` run on `main`.

### F-06 (Low): Qt 6.11.2 lacks the security fixes in 6.11.3

**Evidence.** `config/vcpkg.json` overrides Qt to 6.11.2, although the pinned registry also offers 6.11.3 and 6.12.0. The relevant advisories are:

| CVE | Component | Affected versions | Severity | Fixed in |
|---|---|---|---|---|
| CVE-2026-95620 | Use-after-free in `QNetworkAccessManager`'s HTTP/2 handling | 6.9.0 to 6.11.2 | Qt rates it a denial of service by a malicious or compromised HTTP/2 server (CVSS 4.0 score 2.1) | 6.11.3 |
| CVE-2026-105923 | Null-pointer dereference in Qt Quick VectorImage | Up to 6.11.2 | Not recorded here | 6.11.3 |
| CVE-2026-105925 | Excessive allocation in `QXmlSimpleReader` | Not recorded here | Not recorded here | 6.11.3 |
| CVE-2026-107479 | Integer truncation in `QTextCodec` conversion functions | Up to 6.11.2 | Low | Not recorded here |

For two further CVEs on Qt's list, CVE-2026-76151 and CVE-2026-105946, I could not determine the fixed version.

**Reachability.** In the default configuration, the exposure is limited:

- **HTTP/2.** The client disables HTTP/2 for every HTTPS request created through its `AccessManager` unless `OWNCLOUD_HTTP2_ENABLED=1` is set (upstream `src/libsync/accessmanager.cpp`, lines 106–111). Its QML engine obtains network managers from a factory that returns the same `AccessManager` (`src/gui/systray.cpp`, lines 131 and 1475–1477). The remote-wipe check uses a plain `QNetworkAccessManager` (`src/gui/remotewipe.cpp`, line 22), where Qt 6's default would allow HTTP/2, but it only talks to the user's own server over TLS.
- **`QXmlSimpleReader` and VectorImage.** Upstream uses neither, although `Qt6Core5Compat.dll` and three `Qt6QuickVectorImage*` DLLs are shipped.
- **`QTextCodec`.** Upstream uses it only to test whether file names can be encoded in the local code page (`src/libsync/discovery.cpp`, lines 351–358). Those inputs are far too small to trigger an integer truncation.

**Recommendation.** Move to Qt 6.11.3 or 6.12 within the same pinned registry. Keep Nextcloud's HSTS patch, which is still needed because the erase-then-use defect remains in `qhsts.cpp` at v6.11.3. Then review the remaining 28 dependency ports for known vulnerabilities, using scanners only as a starting point.

### F-07 (Low): A tag named `main` would satisfy every default-branch gate

**Evidence.** Several gates compare a short ref name with the default branch:

- the attestation job's condition, `github.ref_name == github.event.repository.default_branch` (`build-arm64.yml`, line 189)
- the dependency workflow's job conditions (`build-dependencies.yml`, lines 24 and 31)
- the restore side's `trusted_run`, which compares a run's `head_branch` with the default branch (`dependency-cache.py`, lines 93–97)

For a run started on a tag, GitHub reports the tag's short name in both `ref_name` and `head_branch`. A tag called `main` would therefore pass all of these checks while pointing at any commit.

Only `produce()` compares the full `GITHUB_REF` with `refs/heads/main` (lines 286–287). That check runs from the code at the tag's commit, so whoever creates the tag can remove it. I did not test this, because doing so would require creating a tag in the repository.

**Impact.** Today, anyone who can create tags can also push to `main` (F-01), so this gap adds nothing yet. Once branch protection exists, however, a tag named `main` would let someone inject trusted cache artifacts, or obtain attestations for unreviewed code, without touching the protected branch.

**Recommendation.**

- Compare full refs in workflow conditions, for example `github.ref == 'refs/heads/main'`.
- Have `trusted_run` also require that the run's `head_sha` is on the default branch.
- Restrict tag creation with a ruleset.

### F-08 (Low): Attestations do not distinguish approved builds from candidate builds

**Evidence.** `build-arm64.yml` attests whenever the event is not a pull request and the ref name is the default branch (line 189). That condition also covers runs called from two other workflows, both of which grant `id-token: write` and `attestations: write`:

- `check-upstream.yml`, whose candidate build compiles a newly detected upstream tag that nobody has approved
- `build-after-dependencies.yml`

The README tells users to verify a bundle with `gh attestation verify ./verified-build.zip --repo OWNER/REPO` (line 137). That command would accept a candidate build of unreviewed upstream code as readily as an approved one.

`publish.py` compensates by requiring a `workflow_dispatch` run at the current head and a source lock equal to the approved lock. Releases are therefore protected, but users who follow the README are not.

**Recommendation.** Attest only approved builds, or include the candidate flag in the name of the attested file. Document a stricter verification that uses `--signer-workflow` naming `build-arm64.yml` and `--source-ref refs/heads/main`. It should also check that the bundle's `source-lock.json` records `candidate: false` and the expected upstream commit.

### F-09 (Low): Test, development and debugging components ship in the MSI

**Evidence.** `scripts/package.ps1` assembles the payload broadly:

- It copies every DLL from the vcpkg prefix's `bin` directory (line 19).
- It copies the whole vcpkg `share` tree into `licenses/dependencies` (line 20).
- It also runs `windeployqt` (line 32) and adds the offscreen platform plugin (line 38).

As a result, the MSI ships the following components:

- `cmocka.dll`, a unit-test framework
- `Qt6Test.dll` and `Qt6QuickTest.dll`
- `Qt6HttpServer.dll`, which upstream uses only in two tests (`test/CMakeLists.txt`, lines 12–42)
- `Qt6DesignerComponents.dll`, `Qt6UiTools.dll` and `Qt6QmlCompiler.dll`
- `pkgconf-8.dll`, a build tool
- OpenSSL's `legacy.dll` provider
- the `qmldbg_*` QML debugging plugins, which are inert because upstream defines `QT_QML_DEBUG` only for Debug builds
- the VectorImage modules
- the offscreen platform plugin

None of these is imported by a shipped executable, although I did not trace every dynamic QML load.

The MSI also contains Microsoft's `dxcompiler.dll` and `dxil.dll`. No repository script copies them and no vcpkg port provides them. They were most likely deployed from the Windows SDK by `windeployqt`, which does this unless `--no-system-dxc-compiler` is passed.

**Impact.** There is no direct vulnerability. However, every unnecessary DLL has costs:

- It enlarges the attack and maintenance surface.
- It will appear in future vulnerability reports and SBOMs.
- It adds licence obligations, because not every Qt module is offered under LGPL-3.0, so each shipped add-on module's licence must be honoured.

**Recommendation.** Ship only the DLLs that the shipped executables and plugins actually import, plus an explicit allowlist of QML modules and Qt plugins. Copy only the `copyright` files from `share`. Decide deliberately whether the DirectX shader compiler is needed.

### F-10 (Low): 42 images lack Control Flow Guard, including all three Explorer shell extensions

**Evidence.** My parser found that 42 of the 181 PE images lack the `GUARD_CF` flag:

- **Explorer shell extensions:** `CfApiShellExtensions.dll`, `NCContextMenu.dll` and `NCOverlays.dll`, which Explorer loads in-process.
- **Libraries built separately with `nmake`:** `libp11.dll`, `pkcs11.dll` and `pkcs11prov.dll`.
- **Every non-Qt library built by vcpkg:**
  - Cryptography and TLS: `libcrypto-3-arm64.dll`, `libssl-3-arm64.dll` and OpenSSL's `legacy.dll`.
  - Database and compression: `sqlite3.dll`, `libz.dll`, `zstd.dll`, `liblzma.dll`, `bz2.dll` and the three Brotli DLLs.
  - Text and image handling: the five ICU DLLs, `freetype.dll`, the five HarfBuzz DLLs, `libpng16.dll` and `jpeg62.dll`.
  - Other libraries: the four PCRE2 DLLs, `KF6Archive.dll`, `qt6keychain.dll`, `kdsingleapplication-qt6.dll`, `double-conversion.dll`, the two md4c DLLs, `cmocka.dll` and `pkgconf-8.dll`.

The Qt libraries and the client's own executables and libraries have CFG; `nextcloud.exe`, for example, has DllCharacteristics `0xC160`. All 181 images have ASLR, high-entropy ASLR and DEP.

**Impact.** CFG makes control-flow hijacking harder after memory corruption. A DLL without CFG that is loaded into a CFG-protected process does not have its own indirect calls checked, and every address in its image counts as a valid call target. That weakens the mitigation for both `explorer.exe` and the client. This is a hardening gap, not a vulnerability. I did not compare with the official x64 binaries.

**Recommendation.** Add `/guard:cf` to the triplet's compiler and linker flags, to the `nmake` build of libp11, and to the client's shell-extension targets. Then extend `pe_audit.py` to require CFG for every image that is not signed by Microsoft.

### F-11 (Low): The installer presents itself as the official product and replaces it in both directions

**Evidence: identity.** The MSI takes on the official product's identity:

- Its `Manufacturer` is `Nextcloud GmbH`.
- Its `UpgradeCode` is `{FD2FCCA9-BB8F-4485-8F70-A0621B84A7F4}`, identical to upstream's (`NEXTCLOUD.cmake`, line 140).
- The upstream authoring it converts declares `MajorUpgrade` with `AllowDowngrades="yes"` (converted `Nextcloud.wxs`, line 30).

The comment above `package.ps1` line 60 shows that keeping the official identity and upgrade code is deliberate.

**Evidence: script custom actions.** The authoring also carries upstream's script custom actions:

- `EnsureACL` is a JScript action that runs deferred and without impersonation, that is, as LocalSystem. It calls `icacls` to remove inherited permissions when the install directory is outside Program Files.
- `ExecNsisUninstaller` also runs as LocalSystem. It executes an uninstaller whose path it reads from HKLM.
- `RegistryCleanupCustomAction` is an immediate VBScript action whose failures are ignored.

**Impact.**

- **Replacement in both directions.** On a laptop that has the official x64 client, installing this MSI removes the official client and adopts its configuration. Installing any official x64 MSI later, whether older or newer, removes this one. That may be the intended migration path, but it is untested (F-02).
- **Publisher shown.** Windows will show the unsigned package's publisher as Nextcloud GmbH. That matters for public distribution and should be reviewed against Nextcloud's trademark guidelines.
- **Elevated actions.** These actions take their inputs from HKLM and from installer properties that a standard user cannot set, so I found no privilege-escalation path in them.
- **VBScript.** The VBScript action will silently stop working once Windows removes VBScript, which Microsoft has announced.

**Recommendation.** Decide explicitly whether replacing the official client is desired. If it is, test the replacement in both directions; if not, use a distinct upgrade code. Set `Manufacturer` to whoever actually distributes the build.

### F-12 (Low): WiX authoring is rewritten by unchecked string replacements outside the patch register

**Evidence.** `package.ps1` changes the converted upstream authoring with seven `String.Replace` calls (lines 62–67 and 70). Together they:

- add "(Unofficial ARM64)" to the product name
- switch to `ProgramFiles64Folder` and `Win64="yes"`
- move the `TARGETDIR` block under `INSTALLDIR`
- raise `InstallerVersion` to 500
- set the default of `SKIPAUTOUPDATE` to 1

Line 83 substitutes the ARM64 WiX utility custom-action binary.

None of these edits is listed in `patches/manifest.json`, and `String.Replace` silently does nothing when its pattern is absent. `verify-build.ps1` checks the resulting template, `ALLUSERS` and `SKIPAUTOUPDATE`. It does not check the product name, the moved block or the installer version. Line 108 also suppresses WiX warning 1076 without a recorded reason.

I checked the moved block. It contains only registry components (`RegistryVersionInfo`, `RegistryDefaultSettings` and `RegistryUriHandler`), so it moves no files.

**Recommendation.** Move these edits into a registered, hash-checked patch against the WiX authoring, or assert that each replacement matches exactly once. Record why warning 1076 is suppressed.

### F-13 (Low): Candidate pull-request automation is likely to fail and then rebuild daily

**Evidence.** `scripts/create-candidate-pr.py` opens a draft pull request with the workflow's `GITHUB_TOKEN`, but the repository setting that allows Actions to create pull requests is off. `check-upstream.py` decides whether a candidate is new by looking for an existing pull request (lines 107–108). Once a pull request has been refused, every scheduled run would therefore detect the same candidate and start another full candidate build. `check-upstream.yml` has never run, so this is a prediction from the code and settings.

**Recommendation.** Either enable the setting deliberately, which is reasonable once `main` requires reviews, or record handled candidates durably, for example as a branch or an issue.

### F-14 (Low): Several README statements are inaccurate

Several README statements do not match the evidence:

- **Patch count and scope.** README line 25 says the repository's "three Nextcloud patches touch CMake/WiX build files only; a fourth patch retains Nextcloud's Qt HSTS fix". In fact, there are four Nextcloud patches. The fourth, `0004-date-boundaries-utc.patch`, changes application code in `src/gui/filedetails/datefieldbackend.cpp`, and the HSTS patch is a fifth patch, applied to Qt.
- **Source retention.** README lines 214–215 say the tested MSI's source inputs "remain in the compiled checkpoint". That checkpoint expires on 2026-12-07 (F-05).
- **Tests.** The statement that all 104 upstream tests passed is accurate at the level of test executables, but some test functions were skipped internally (F-02).

By contrast, I confirmed the README's statements about updates, TLS and bundled material:

- No update URL is redirected, because the updater and crash reporter are compiled out.
- TLS checks are unchanged, because the patches touch no network code.
- No telemetry, root certificates, private keys or secrets are bundled. The patches and build scripts add no telemetry endpoint, and the payload contains no PEM certificate or private key.

### F-15 (Info): Builds triggered by a finished dependency run use the newest `main`, not the producer's commit

`build-after-dependencies.yml` runs when a producer run completes and calls `build-arm64.yml`. That workflow checks out the default branch as it is at that moment, not the producer run's `head_sha`. If `main` has moved in between, the consumer builds a different commit from the one that produced the cache. Restoration is keyed by ABI hash and the build uses `--only-binarycaching`, so a mismatch makes the build fail rather than silently mixing inputs. Even so, the provenance record should state both commits.

### F-16 (Info): Runner build paths are embedded in the binaries

The images embed `D:\a\_temp\nc\…` source and PDB paths. These reveal only the runner's directory layout. Upstream's `qt.conf` uses relative paths, which stops Qt from using any compiled-in prefix at run time.

### F-17 (Info): OpenSSL reads configuration from admin-only default locations

`libcrypto` was built with these compiled-in directories:

- `OPENSSLDIR`: `C:\Program Files\Common Files\SSL`
- `ENGINESDIR`: `C:\Program Files\OpenSSL\lib\engines-3`
- `MODULESDIR`: `C:\Program Files\OpenSSL\bin`

Standard users cannot write to these locations, so they cannot plant an `openssl.cnf` or a provider there. However, an administrator-installed OpenSSL distribution that places a configuration file there would change this client's TLS defaults. Building OpenSSL with these directories under the client's own installation directory would remove that dependency on unrelated software.

## 5. Upstream source authenticity and patch audit (brief §4)

### 5.1 Source authenticity

**The release.** The build targets Nextcloud Desktop 35.0.5, which was the latest upstream release at audit time. The tag `v35.0.5` is an annotated tag object (`3b511b2…`) created by Jyrki Gadinger on 2026-11-30, and GitHub reports that it carries a valid signature. It points to commit `ff17eae15133515d7bf9031f47cc6be271b140ca`, which is the commit pinned in `config/versions.json`.

**How the pipeline fetches it.** `scripts/fetch-upstream.ps1` fetches `refs/tags/v35.0.5` at depth 1 from `https://github.com/nextcloud/desktop.git` and resolves it to a commit. It refuses to continue if that commit differs from the pin, and it also checks the version recorded in `VERSION.cmake`. The pipeline does not verify the tag signature itself, but the commit pin is the stronger control, and I confirmed separately that the signed tag resolves to the pinned commit. Upstream has no Git submodules at this commit.

**Other source repositories.** These are fetched by exact commit through `Get-PinnedRepository`, which also disables Git hooks:

- vcpkg at `a7ec8170916d8c01ce1efc151de2b36aec45702b`
- the Qt recipe, exported from tree `afa1f0a738df218e1e206f7de5dce8f2296a68a9`, which is the `ports/qtbase` tree of vcpkg commit `b08975f` ("[qt] Update to 6.11.2")
- `actions/upload-artifact` at `b7c566a`

**Substitution.** Silently substituting the upstream source would require a change to `config/versions.json`, which would be visible in review. A manually requested candidate tag deliberately has no expected commit. Such a build is marked `candidate: true` in `source-lock.json`, and `publish.py` will not publish it.

### 5.2 Patches

All five patches match the hashes in `patches/manifest.json`. `scripts/apply-patches.ps1` checks those hashes, runs `git apply --check --whitespace=error-all` before applying, and finishes with `git diff --check`. Applied to `ff17eae`, the four Nextcloud patches change eight files: seven build files and the date-field backend. The table below answers the brief's six questions for each patch.

| Patch | 1. What it changes | 2. Why it is needed | 3. ARM64-specific | 4. Changes application behaviour | 5. Security or privacy risk | 6. Smaller or more upstream alternative |
|---|---|---|---|---|---|---|
| `0001-windows-arm64-installer-target.patch` | Derives the Windows target architecture from the compiler's target rather than from pointer size, and stops with an error for an unknown target. Touches `admin/win/CMakeLists.txt`, `admin/win/msi/CMakeLists.txt`, `admin/win/msi/Platform.wxi`, `admin/win/tools/NCMsiHelper/NCMsiHelper.wxs` and `admin/win/tools/NCMsiHelper/CMakeLists.txt` | Upstream maps every 64-bit build to x64, which would produce x64 installer metadata | Yes | No; installer metadata only | None found; failing on an unknown target is the safe default | Already minimal; it is the natural upstream contribution |
| `0002-cfapi-sdk-host-tools.patch` | In `src/libsync/vfs/cfapi/shellext/CMakeLists.txt`, selects `midl.exe` and `cppwinrt.exe` from the Windows SDK directory that matches the build host's processor instead of assuming x64 | These tools run on the build host while generating the shell extension's COM and WinRT code | Yes, for native ARM64 build hosts | No; the generated code does not depend on the tool's architecture | None | Running the x64 tools under emulation; the patch is small and could be upstreamed |
| `0003-static-installer-helper-runtime.patch` | In `admin/win/tools/CMakeLists.txt`, links the installer helper tools, including the custom-action DLL, against the static C runtime | They run before the app-local runtime is installed, and ARM64 systems cannot be assumed to have the ARM64 Visual C++ redistributable | Indirectly; it follows from this project's app-local runtime packaging | No change to installer logic | Only the usual cost that runtime fixes need a rebuild | Installing the Visual C++ redistributable as a prerequisite, which is larger. The verification step's rejection of redistributable imports in custom-action binaries confirms the effect |
| `0004-date-boundaries-utc.patch` | Two lines in `src/gui/filedetails/datefieldbackend.cpp`: the date picker's minimum and maximum are built from milliseconds in UTC, matching the getters, which already use `startOfDay(QTimeZone::utc())` | A genuine consistency fix that matters in time zones other than UTC | No | Yes, but only which dates the share-expiry and similar pickers allow at their boundaries | None; the server enforces sharing policy independently | Should be upstreamed. The repository tests it with its own probe (`tools/datefield-probe`) and script, and krotkeN carries the same change plus an equivalent third line |
| `dependencies/0001-qtbase-hsts-expired-policy.patch` | Fixes a use of an iterator after the expired HSTS policy it refers to has been erased. Byte-identical to `qtbase-hsts-expired-policy.diff` in KDE Craft's Nextcloud blueprints, which Nextcloud's official Windows build applies | A memory-safety defect reachable from server responses | No | Preserves parity with official builds | Reduces risk | None smaller. Still needed on Qt 6.11.3, where I confirmed the defect is present |

### 5.3 Build-time transformations and configuration overrides

The brief asks that transformations outside `patches/` receive the same scrutiny. I found the following. None changes application source.

| Transformation | What it does and why | ARM64-specific | Behaviour change | Risk | Smaller or more upstream alternative |
|---|---|---|---|---|---|
| Qt recipe overlay (`dependencies.ps1`, insertion at line 25) | Exports `ports/qtbase` from pinned tree `afa1f0a` and inserts `hsts.patch` into the recipe's patch list | No | The HSTS fix only | Low; the insertion is not checked to apply exactly once | Keep it, and assert the insertion |
| `config/vcpkg.json` and `config/arm64-native.cmake` | Pin Qt 6.11.2 and its features, and define a triplet that builds dynamic, release-only libraries for ARM64 | The triplet is | Defines the dependency set | Qt version (F-06); no CFG flags (F-10) | Qt 6.11.3 or later |
| CMake options (`build-arm64.ps1`, lines 99–104) | Turn off the updater and crash reporter; turn on tests, shell integration, Windows tools and the MSI; set `PLUGINDIR=bin` | No | No update checks or crash uploads; the VFS plugins are installed beside the executable | Reduces risk; upstream uses `PLUGINDIR` only as an install destination in CMake, never as a run-time search path | These are upstream's own options |
| Icon tooling (`build-arm64.ps1`, lines 92–101) | Builds the repository's SVG renderer and an `icotool` wrapper and passes them to upstream's CMake in place of converters that are not available here | Effectively | Only the generated icon images | Low; small, tested build-time code | Upstream's usual converters, where they exist for ARM64 |
| libp11 build (`build-arm64.ps1`, ending at lines 65–66) | Builds libp11 0.4.21 with `nmake` and writes `libp11.pc` | No; libp11 is simply not in vcpkg | Provides the PKCS#11 support that upstream requires for client-side encryption with hardware tokens | Low; the tarball is hash-pinned | A vcpkg port |
| WiX conversion and rewrites (`package.ps1`, lines 58–85 and 107–108) | Converts upstream's WiX v3 authoring to WiX 5 and edits it | Partly | Product name, 64-bit folder, `SKIPAUTOUPDATE=1`, ARM64 custom-action binary | F-11 and F-12 | A registered patch |
| Payload assembly (`package.ps1`, lines 19–38) | Runs `windeployqt`, copies all DLLs, the `share` tree and upstream's `qt.conf`, and adds the offscreen platform plugin and all TLS plugins | No | Extra components | F-09 | An allowlist of the DLLs the shipped binaries actually import |
| Runtime pruning (`prune-unused-crt.py`) | Removes the unused x64 compatibility `vcruntime140_1.dll` | Yes | None | Low | None needed |
| Toolchain environment (`common.ps1`, lines 85–128) | Requires a native ARM64 host, enters `vcvarsall arm64`, filters `PATH` and clears vcpkg's binary sources | Yes | None | Reduces risk | None needed |

### 5.4 Security-sensitive areas and network behaviour

Apart from the date picker, the patches touch no C++ file. None of the sensitive areas in the brief is changed at source level, namely:

- authentication and login flows
- credential storage
- TLS validation
- HTTP communication
- upload and download
- deletion and synchronisation
- conflict resolution
- database access
- file permissions
- IPC
- the Cloud Files API
- Explorer integration
- updates
- telemetry and logging

The differences that do exist are at build level:

- **Updates and crash reporting.** The updater and crash reporter are compiled out. This removes two sources of outbound traffic and prevents an x64 update from replacing the build.
- **Credentials.** They are stored through QtKeychain 0.18.0 in Windows Credential Manager, as upstream does.
- **TLS.** It is provided by Qt's OpenSSL backend on OpenSSL 3.5.10, with the Schannel and certificate-only backends also deployed.
- **Sync journal.** It uses SQLite 3.54.1 built by vcpkg rather than Craft's build.
- **Explorer extensions and Cloud Files integration.** They are compiled by MSVC for ARM64 from unchanged upstream source.

I found no new URL, host or telemetry endpoint in the patches or build scripts. The payload contains no bundled CA certificates or private keys, and the downloaded artifacts contain no token-like strings. The core synchronisation logic in `src/libsync` is unchanged, as is the `nc://` URL handler that upstream registers.

## 6. Comparison with the community ports (brief §5)

**Commits examined.**

- **Dudiebug.** I examined `Dudiebug/nextclouddesktoparm` at `ebeb1af4a0139e3e8f1f401cc740e2b89a747553` (2026-10-06). It is built on upstream commit `8cda11a` (2026-04-09), which predates 35.0.5.
- **krotkeN.** I examined `krotkeN/desktop` on branch `arm64-windows` at `35d2c5bd84e78628fb6daf9c58e73e17bcdf699a` (2026-12-04, a merge of upstream `master`). I also examined commit `4935933` (2026-12-02), which this repository's research pinned. krotkeN's merge base with upstream `master` is `a7e0262`, and its merge base with the `v35.0.5` tag is `f408ff8`, so it builds a development snapshot rather than the stable release.

**Dudiebug's approach.** It changes five files: a 418-line patcher that adapts KDE Craft, Nextcloud's own build system, for ARM64, plus three workflows. The workflows pin actions by SHA but run with `contents: write`. Its delta reproduces the diff hash recorded in this repository's research (`69ebe87f…`). Building with Craft keeps parity with Nextcloud's packaging. The trade-offs are an older upstream base, dependence on Craft's changing recipes, and publishing from CI with a writable token.

**krotkeN's approach.** Its fork changes 19 files, and several of those changes are security-relevant:

- Windows Defender exclusions added through `Add-MpPreference`
- an unpinned `pip install aqtinstall`
- a depth-1 clone of vcpkg's `master` branch
- code signing through repository secrets and a PFX file
- a custom update feed
- a change to the updater's redirect policy

**How this repository compares.** It takes no source or binaries from either port, as README line 6 states and as its fetch logic confirms. It also copies none of krotkeN's security-sensitive changes. Against the brief's questions, I reached the following conclusions:

- **Unnecessary modifications.** I found none in the application source. The only unnecessary complexity is the caching machinery.
- **Overlooked fixes.** I found no compatibility fix in either port that this repository lacks, apart from krotkeN's third date-handling line, which is equivalent to what this repository already does.
- **Toolchain choice.** The vcpkg, MSVC and WiX approach is justified on grounds of transparency, since everything is pinned and built from source. The cost is that its dependency builds diverge from the Craft-based set in official releases, so behaviour can differ in ways that tests do not cover.
- **Features.** This repository preserves more upstream behaviour than krotkeN, because it keeps upstream's MSI authoring, shell integration and files-on-demand support and changes no application logic. Unlike krotkeN, it does not provide automatic updates.
- **Simplification.** The repository could be simplified substantially without losing security. The obvious candidate is the cache (§13).

**Official status.** Upstream still offers no official native ARM64 build. Issue #1677 is open, with 30 comments, and was last updated on 2026-12-02. The official download index lists only `Nextcloud-35.0.5-x64.msi` and does not mention ARM64, and the `v35.0.5` GitHub release has no assets.

## 7. Dependencies and supply chain (brief §6)

### 7.1 Downloads and inputs

| Input | Source | Pin | Verification |
|---|---|---|---|
| Nextcloud source | `github.com/nextcloud/desktop`, tag `v35.0.5` | commit `ff17eae` | commit comparison |
| vcpkg registry | `github.com/microsoft/vcpkg` | commit `a7ec817` | fetched by SHA, hooks disabled |
| Qt recipe | vcpkg history | tree `afa1f0a` (commit `b08975f`) | Git tree ID |
| vcpkg tool | GitHub release `2026-11-30`, `vcpkg-arm64.exe` | SHA-256 `24812d93…` | `Get-VerifiedDownload`; matches GitHub's asset digest |
| Port sources: Qt, OpenSSL and the rest | upstream project URLs and Qt mirrors named in each recipe | SHA-512 in the pinned registry | verified by vcpkg; consumers restore them as 77 cached archives |
| vcpkg helper tools, such as MSYS2 packages, Perl, NASM and Meson, as each port requires | URLs defined by vcpkg | SHA-512 in the pinned registry | verified by vcpkg; I did not list which ones the producers fetched |
| libp11 0.4.21 | GitHub release | SHA-256 `efdb523a…` | verified; matches GitHub's asset digest |
| WiX 5.0.2 (five packages) | `api.nuget.org` | SHA-256 for each | hash check and `dotnet nuget verify --all`; installed only from a local feed |
| GitHub Actions | `github.com` | 40-character SHAs | resolve to official release tags |
| Upload code for the cache | `actions/upload-artifact` | commit `b7c566a` | fetched by SHA |
| MSVC 14.52.37025, Windows SDK 10.0.26100.0, Python, PowerShell, .NET, Node.js, Git | GitHub runner image 20261127.230.1 | image version recorded | cannot be verified |

The supply chain is clean in the following respects:

- No dependency comes from a mutable branch, a floating tag or a dynamically resolved URL.
- The repository's one generic downloader, `Get-VerifiedDownload` in `common.ps1`, accepts only HTTPS URLs and verifies SHA-256 both on download and when reusing its cache.
- No remote script is downloaded and executed. There is no `pip install`, no `npm install`, no `iex` or `irm`, and no download piped into a shell.
- Integrity never rests on a download location alone.

The only inputs that could be replaced without detection are the tools preinstalled on the runner image, which are trusted implicitly.

### 7.2 Inventory and known vulnerabilities

The vcpkg status database lists 38 ports.

| Group | Packages and versions | Vulnerability review |
|---|---|---|
| TLS and cryptography | openssl 3.5.10 | As far as I could establish, this is the current patch release of the 3.5 long-term-support series. The sources I found disagreed on its release date and on how many fixes it contains, so it should be rechecked at release time |
| Qt | qtbase, qtdeclarative, qtsvg, qtwebsockets, qt5compat, qtshadertools, qttools, qthttpserver and qtlanguageserver, all 6.11.2 | See F-06 |
| Storage and compression | sqlite3 3.54.1, zlib 1.4, zstd 1.6.0, liblzma 5.8.4, bzip2 1.0.8#6, brotli 1.2.1 | Not reviewed |
| Text, fonts and images | icu 79.1, pcre2 10.49#3, double-conversion 3.4.0, harfbuzz 15.1.0#1, freetype 2.15.0, libpng 1.6.59#1, libjpeg-turbo 3.2.1#1, md4c 0.6.0 | Not reviewed |
| Application libraries | qtkeychain-qt6 0.18.0, karchive 6.32.0, kdsingleapplication 1.2.1, ecm 6.32.0, and libp11 0.4.21 (built outside vcpkg) | Not reviewed |
| Test and build tools that should not ship | cmocka 2.0.4, pkgconf 3.0.3#1 | Not reviewed; see F-09 |
| Headers and build helpers | egl-registry, opengl-registry, opengl, vcpkg-cmake, vcpkg-cmake-config, vcpkg-cmake-get-vars, vcpkg-make, vcpkg-tool-meson | Not applicable at run time |

### 7.3 Precompiled binaries

The build cannot avoid trusting some precompiled binaries, so I list them here to make that trust explicit:

- **Microsoft toolchain and runtime.** The compiler, the linker, the Windows SDK tools `midl` and `cppwinrt`, the app-local Visual C++ runtime DLLs, and the DirectX shader compiler DLLs deployed by `windeployqt`.
- **vcpkg.** The `vcpkg-arm64.exe` tool.
- **WiX.** Its .NET assemblies and its native custom-action DLL `Wix4UtilCA_A64`, taken from the verified NuGet packages. The custom-action DLL ends up inside the MSI and runs during installation.
- **Runner tools.** Python, PowerShell, .NET, Node.js and Git.

None of these has an established correspondence with its source. Within the shipped payload, only the Microsoft runtime and shader-compiler DLLs carry embedded signatures (§10).

### 7.4 Licensing

The licences break down as follows:

- **Nextcloud Desktop and this repository's helper scripts:** GPL-2.0-or-later.
- **Qt:** most modules are offered under LGPL-3.0, but some add-on modules are not, so each shipped module needs checking (F-09).
- **OpenSSL 3.x:** Apache-2.0.
- **Most other dependencies:** permissive licences, such as MIT, BSD, zlib, Unicode and FreeType-style licences, which require their notices to be kept.
- **Microsoft runtime DLLs:** redistributed under Visual Studio's redistribution terms.
- **WiX custom-action DLL:** distributed under the Microsoft Reciprocal License.

The MSI carries the dependencies' notices by copying the whole vcpkg `share` tree, which satisfies attribution but ships much more than the notices. Dynamic linking satisfies LGPL's relinking requirement. The gap is corresponding source for the GPL and LGPL components, including the patched `qtbase`, as F-05 describes.

## 8. Binary cache and compiled checkpoints (brief §7)

### 8.1 How the mechanism works

**The producer.** `build-dependencies.yml` can only be started manually (`workflow_dispatch`). It runs a `cache-producer-v2` job that does nothing except print a message, and then five package jobs (`base`, `icons`, `qml`, `full` and `warm`). These jobs run vcpkg with `VCPKG_BINARY_SOURCES="clear;files,<dir>,readwrite"` and upload each built package as an artifact, which is kept for 30 days.

**Consumers.** `build-arm64.yml` and `diagnose-test.yml` restore packages through `dependency-cache.py` in these steps:

1. List the producer workflow's runs.
2. Filter them with `trusted_run` and `producer_boundary`.
3. Download the artifacts of the selected runs.
4. Verify each artifact's GitHub digest.
5. Validate each zip's single member and its `CONTROL` fields.
6. Run vcpkg with `--only-binarycaching`, so that any missing package fails the build instead of being compiled.

**Compiled checkpoint.** The build job archives its compiled tree, logs the SHA-256 and uploads the archive, which is kept for three days. The validation job and the diagnostic workflow then:

1. download the archive
2. check its SHA-256 against a job output or, in the diagnostic workflow, against an input supplied by whoever started the run
3. call `run-build-stage.ps1`, which refuses the checkpoint unless the following all match the current checkout and environment (lines 10–18): the compilation-inputs hash, the patch hash, the Visual C++ tools version, the Windows SDK version, the runner image version and the working path

The compilation-inputs hash (`common.ps1`, lines 24–42) covers:

- the upstream commit
- `versions.json`, `vcpkg.json`, the triplet and the patch manifest
- seven build scripts
- the patch and tool directories

The repository does not use `actions/cache`, so poisoning through GitHub's Actions cache service does not apply.

### 8.2 Answers to the brief's questions

**Can untrusted pull requests or branches poison trusted caches?** No, with one latent exception. Pull-request runs of `build-arm64.yml` only consume artifacts. `trusted_run` accepts a run only if all of the following hold:

- it was started manually
- it came from the producer's workflow ID
- its head repository is this repository
- it has no associated pull requests
- its `head_branch` is the default branch

Runs from other branches are therefore rejected, and pull requests from forks cannot start manual runs. The exception is a tag named `main` (F-07).

**Can a malicious workflow replace a dependency checkpoint?** Not from outside the producer workflow. Artifacts are uploaded with `overwrite: false`, artifacts from other workflows are ignored because the workflow ID must match, and pull requests cannot upload into trusted runs. However, any run of the producer workflow on `main` can add new artifacts, which the newest-wins rule will prefer (F-04). That includes a run whose workflow file has been modified and any code executing inside a run.

**Can stale or incompatible binaries be restored?** Incompatible binaries cannot be restored. vcpkg's ABI hash covers the port, version, triplet, compiler and dependencies, the `CONTROL` file's `Abi` and `Architecture` fields are validated, and `--only-binarycaching` turns any missing package into a build failure. Staleness is bounded by the 30-day retention, but the legacy snapshots deliberately admit older runs (F-03).

**Can checkpoints be reused across incompatible source or dependency revisions?** Not for source or for dependency definitions. The compilation-inputs hash binds all of the following:

- the upstream commit
- `versions.json`, which pins the vcpkg commit and the Qt recipe tree
- `vcpkg.json`, the triplet and the patch manifest
- the build scripts, the patches and the helper tools' sources

`run-build-stage.ps1` refuses any mismatch in these, as well as in the toolchain and image versions. However, the checkpoint metadata records no hashes of the restored dependency binaries. That link exists only through the run's cache-restore record.

**Can cached binaries bypass source integrity verification?** Yes, inherently. A restored package is trusted because of its ABI hash and the identity of the run that produced it. Whether it really corresponds to the verified source depends entirely on that producer run's integrity, and consumers cannot rebuild the package to check because they use `--only-binarycaching`. That is acceptable for iteration but not for a release (F-03 and F-04).

**Can a valid checksum be replaced alongside a malicious artifact?** For dependency packages, yes. GitHub computes the digest at upload and reports it through its API, so anyone who can upload within a trusted run automatically gets a matching digest. The digest protects against corruption, not against a malicious upload from a trusted run. For the compiled checkpoint, the answer depends on the workflow:

- In `diagnose-test.yml`, whoever starts the run supplies both the run ID and the expected SHA-256, so the hash is only as trustworthy as that person.
- In `build-arm64.yml`, the hash passes as a job output within the same run, which is stronger.

**Is artifact identity bound to the correct repository, workflow, run, commit and build configuration?**

- **Repository:** yes, through `head_repository.id`.
- **Workflow:** yes, through the workflow ID, and through the workflow path for checkpoints.
- **Run:** yes.
- **Build configuration:** yes, through the ABI hashes and the checkpoint fields.
- **Commit:** only partly. Any trusted producer run on `main` among the latest 100 qualifies, whatever its commit. `diagnose-test.yml` does not check the checkpoint run's `head_sha`; it relies instead on the compilation-inputs hash, which is the more meaningful binding.

**Can failed or partially completed builds contaminate later successful builds?** Yes, both by design and in fact. The boundary check accepts runs regardless of their conclusion, and the tested MSI contains 38 packages from failed runs (F-03). Each of those packages is complete and passed the ABI checks, so the contamination here concerns provenance rather than corrupted content.

**Can packaging-only runs use application binaries from a different commit?** They can, and they did: the MSI was packaged at `3689b9b` from binaries compiled at `73111b9`. This is safe only because the compilation-inputs hash proves that no compile input changed between those commits, which I confirmed independently by diffing them. Had any input changed, `run-build-stage.ps1` would have refused the checkpoint.

**Can the final installer be traced back to the reviewed source and the exact compilation environment?** Today it can, but only through records hosted by GitHub and artifacts that are about to expire. The chain runs backwards from the MSI as follows:

1. The MSI (`954d4333…`) was produced by diagnostic run 47455807293 at `3689b9b`.
2. That run packaged checkpoint `5D805F4B…` from run 47447450596 at `73111b9`.
3. The checkpoint's `compiled-checkpoint.json` records:
   - upstream commit `ff17eae`
   - compilation-inputs hash `272687d2…`
   - patch hash `CB7FEC42…`
   - MSVC 14.52.37025
   - Windows SDK 10.0.26100.0
   - runner image 20261127.230.1
4. The cache-restore record lists the 50 packages that were linked in, from four producer runs, each with its digest.

The audited commit `9a5dad7` differs from `3689b9b` only in documentation. None of this chain is signed, the checkpoint expires on 2026-12-07 (F-05), and the runner image is identified by version only.

## 9. GitHub Actions and CI/CD security (brief §8, scope chosen by the auditor)

| Workflow | Triggers | Permissions | Role |
|---|---|---|---|
| `validate.yml` | push, pull request | contents: read | the repository's own tests |
| `build-arm64.yml` | manual, called by other workflows, pull request (filtered by path) | contents and actions: read; the attestation job adds `id-token` and `attestations` write | compile, test, package, verify, collect evidence, attest |
| `build-dependencies.yml` | manual | contents and actions: read | dependency producer; uses the local action |
| `build-after-dependencies.yml` | `workflow_run` | contents and actions: read; grants `id-token` and `attestations` write to the build it calls | consumer build after a producer run |
| `check-upstream.yml` | schedule, manual | contents: read; the candidate build gets `id-token` and `attestations` write; the pull-request job gets `contents` and `pull-requests` write | detects new upstream releases; has never run |
| `diagnose-test.yml` | manual | contents and actions: read | repackages a checkpoint; produced the tested MSI |
| `publish-approved.yml` | manual | the publish job gets contents: write, actions: read and attestations: read, in environment `release` | gated publication |
| `benchmark-base-cache.yml` | manual | contents and actions: read | benchmarking; uses the local action, but restoration does not trust its artifacts |

The workflows follow sound practice in several respects:

- Permissions are read-only at the top of each workflow, with narrow escalations per job.
- Every `uses:` reference is a full commit SHA. Each resolves to an official release tag: checkout v7.0.1, upload-artifact v6.0.0, download-artifact v7.0.0 and attest-build-provenance v3.0.0.
- Checkouts use `persist-credentials: false`.
- No workflow uses `pull_request_target`.
- The repository defines no secrets, so workflows rely only on the automatic `GITHUB_TOKEN`.
- Inputs to manual runs are passed through environment variables and validated with regular expressions, rather than interpolated into scripts.
- Pull-request builds can neither produce trusted artifacts nor create attestations.
- The default token is read-only.

The weaknesses are covered in the findings above:

- the missing GitHub-side enforcement (F-01)
- the runtime token forwarded into the build process tree (F-04)
- the ref-name comparisons (F-07)
- the scope of attestation (F-08)
- the candidate pull-request automation (F-13)
- the commit used by workflow-run builds (F-15)

In addition, `build-dependencies.yml` sets `GH_TOKEN` at job level, so every step in those jobs can see it. Its permissions are read-only.

## 10. Installer and shipped binaries

**MSI properties.** The MSI's summary information declares the `Arm64;1033` template. Its properties describe the product as follows:

- **Name and version:** "Nextcloud (Unofficial ARM64)", version 35.0.5.0.
- **Manufacturer:** "Nextcloud GmbH".
- **Installation scope:** per machine (`ALLUSERS=1`), into the 64-bit Program Files folder.
- **Updates:** automatic updates off by default (`SKIPAUTOUPDATE=1`).
- **Reinstall mode:** `REINSTALLMODE=omus`.

The MSI has no digital-signature stream, so it is unsigned, as the README says. Its SHA-256 matches the value in the README.

**Payload.** The payload holds 181 PE images. All of them:

- have machine type ARM64 (`0xAA64`)
- have ASLR, high-entropy ASLR and DEP enabled
- import only Windows system DLLs, API sets or other shipped DLLs, with no debug runtime

139 of them also have CFG (F-10). Eleven carry embedded Authenticode signatures: the nine Visual C++ runtime DLLs, plus `dxcompiler.dll` and `dxil.dll`. The client's own binaries and every dependency are unsigned. That is expected for an unofficial build, but it leaves users with no way to authenticate the publisher. No certificates or keys are bundled.

**Installation behaviour.** The installer keeps upstream's authoring:

- It registers the context-menu and overlay handlers as in-process COM servers that Explorer loads.
- It ships `CfApiShellExtensions.dll`, which Explorer loads for files-on-demand folders.
- It registers upstream's `nc://` URL handler, which runs `"[INSTALLDIR]nextcloud.exe" "%1"`.
- It writes upstream's registry settings.
- It runs upstream's custom actions, described in F-11.

The CI installation used a directory outside Program Files, and the Windows Installer log shows that `EnsureACL` ran there and returned success. That is incidental evidence that upstream's permission-hardening action works with the ARM64 package. The default Program Files location, where that action does not run, was not tested.

**Run-time configuration.** Upstream's `qt.conf` uses relative paths. The OpenSSL defaults and the embedded build paths are covered in F-17 and F-16.

## 11. Verification of the implementation agent's claims

| Claim | Verdict | Evidence |
|---|---|---|
| The 35.0.5 source is pinned | Verified | `versions.json` pins `ff17eae`; the signed tag resolves to it; `fetch-upstream.ps1` refuses any mismatch |
| Native ARM64 compilation succeeded | Verified | The build job of run 47447450596 succeeded; QTest reports an `arm64` MSVC build; all 181 shipped images are `0xAA64` |
| All 104 upstream tests passed | Verified, with a qualification | The JUnit report shows 104 tests with no failures. At least three test functions were skipped internally, and the full number cannot be determined because the output is truncated (F-02) |
| The MSI architecture and import audits passed | Verified independently | My own parser checked architecture, imports and the absence of a debug runtime; the MSI template is `Arm64;1033` |
| Installation, startup, IPC shutdown and uninstallation passed | Verified as described, but narrow in scope | Logs of run 47455807293. The install went to a temporary directory, the GUI ran offscreen with an empty profile, and no physical device or live sync was involved |
| Checkpoints are preserved | Only partly true | The identity binding works as described, but the checkpoint is kept for three days and expires on 2026-12-07 |
| Packaging fixes were validated by 3–5-minute runs | Verified | Runs 47453272432, 47454957957 and 47455807293 took about 4.6, 3.5 and 4.3 minutes. The first two failed, the third succeeded, and only packaging and verification changed between them |
| An unsigned MSI with a SHA-256 checksum was produced | Verified | The MSI has no signature stream, and its hash matches README line 125 |
| No release has been published | True, with a caveat | There are no releases or tags, but the README directs the public to download and install the diagnostic artifact (F-05) |
| The patches touch only build files, apart from the HSTS fix (README line 25) | Inaccurate | Patch 0004 changes application code (F-14) |
| No update redirection, no TLS change, no bundled telemetry, roots, keys or secrets | Verified | Patch diffs, CMake options and a scan of the payload |

## 12. Testing adequacy and a device test plan

**What the existing tests establish.** The current testing shows that:

- the code compiles natively
- upstream's own suite passes on ARM64 Windows 11, including its sync-engine and Cloud Files API tests
- the MSI installs, starts, quits and uninstalls on a hosted runner

The repository adds its own tests: Python unit tests of the cache logic and security boundaries, a probe and script for the date patch, a preflight check of Qt's configuration, a test of the icon renderer, and syntax checks.

**What they do not establish.** None of these tests shows that the client keeps data safe in real use (F-02). That needs a short, written plan on a physical Snapdragon device with a disposable account or test server:

1. **Install and sign in.** Install on a device that has no previous Nextcloud client and sign in through the browser login flow. Confirm that the credential appears in Windows Credential Manager and survives a reboot.
2. **Classic sync.** Using a normal sync folder, create, modify, rename, move and delete files and folders on both sides. Include large files that exercise chunked upload, long paths and non-ASCII names. Force conflicts and verify both copies.
3. **Files-on-demand.** Enable virtual files and check placeholders, hydration on demand, "Always keep on this device", "Free up space", and what happens when a placeholder is opened offline. Confirm that overlays and the context menu work and that `explorer.exe` stays stable.
4. **Interruptions.** Interrupt synchronisation with a reboot, sleep and resume, loss of network and server unavailability, and verify that nothing is lost or duplicated.
5. **Migration from x64.** On a separate machine or image, configure the official x64 35.0.5 client with a test account and a files-on-demand folder. Install this MSI over it and confirm that settings, the account, the sync journal and the placeholders carry over without files being re-downloaded or deleted. Then install the official x64 MSI over this build and check the reverse.
6. **Uninstallation.** Uninstall and confirm that the program and shell extensions are removed while the sync folder, the configuration and the data remain intact.
7. **End-to-end encryption.** If end-to-end encryption will be used, create an encrypted folder with a test account and verify that it interoperates with another client.

## 13. Maintainability

**Size and pace.** The repository is compact in absolute terms but dense: 69 files, including eight workflows, 24 scripts in three languages, a JavaScript action, three C++ tools and ten Markdown documents. All of it was written within one day, across 33 commits.

**Patch flow.** The part that touches the application is small and easy to review: five patches, a manifest and a straightforward build script. It should be easy to carry forward to new upstream releases.

**Where the complexity sits.** The complexity is concentrated in machinery that exists to save compile time:

- the dependency cache, with its producer workflow, restore script, local action, benchmarking workflow, legacy exceptions and namespace compatibility list
- the checkpoint stages that let packaging fixes avoid recompilation

That machinery is also where most of the findings sit. It depends on run IDs and timestamps maintained by hand in `config/cache.json`. A future maintainer would have to understand them, and they will become meaningless once the artifacts they refer to expire.

**Documentation.** It is extensive but has needed repeated correction, and the two most recent commits change only documents. It still contains inaccuracies (F-14), so readers cannot yet rely on it without checking.

**Strengths and risks.** On the positive side, the repository tests its own security boundaries and cache logic (`tests/test_security_boundaries.py` and `tests/test_dependency_cache.py`), and its patch flow is strict and hash-checked. The main long-term risks are continuity and review capacity, because the project has a single maintainer and an automated author.

**A simpler design.** The design can be made substantially simpler without sacrificing security:

- Build the dependencies and the client from source in one release workflow, and accept the multi-hour compile time for releases.
- Keep caching as a convenience for development whose outputs can never reach a release.

## 14. Prioritised recommendations

### Before installing on the production laptop

1. **Rebuild cleanly.** Rebuild every dependency and the client from source in one successful run at the release commit, using Qt 6.11.3 or later with the HSTS patch and without `legacySnapshots` or the extra namespaces, and produce the complete attested bundle (F-03, F-04, F-05, F-06).
2. **Test on a device.** Complete the device test plan in §12, including migration from the official x64 client in both directions and uninstallation (F-02, F-11).
3. **Protect the data.** Keep an independent backup of sensitive data while first using the build, and start with a non-critical folder.

### Before public distribution

4. **GitHub controls.** Configure the GitHub controls described in F-01, and close the ref-name gap described in F-07.
5. **Attestation.** Restrict attestation to approved builds, and correct the README's verification command (F-08).
6. **Source and README.** Preserve corresponding source durably, and either correct or withdraw the README's instructions for downloading and installing the diagnostic MSI (F-05, F-14).
7. **Installer identity.** Decide the installer's identity, meaning its `Manufacturer` and upgrade code, and review it against Nextcloud's trademark guidelines (F-11).
8. **Code signing.** Sign the MSI and the shipped binaries with a code-signing certificate so that users can authenticate the publisher.
9. **Payload and hardening.** Trim the payload and enable CFG (F-09, F-10).

### For maintainability

10. **Packaging hygiene.** Turn the WiX string replacements into a registered patch (F-12), and fix the candidate deduplication (F-13).
11. **Cache.** Simplify the cache or confine it to development builds. If it is kept, require successful runs, deterministic selection and an attestation for each package (F-03, F-04).
12. **Upstream.** Offer the four Nextcloud patches upstream, which would leave only the HSTS patch that Nextcloud already maintains, and follow issue #1677 for official support.
13. **Vulnerability monitoring.** Monitor every shipped component for known vulnerabilities routinely, triaging results manually rather than relying on scanner output.

## Appendix A. Evidence identifiers

| Run | Workflow | Commit | Created (UTC) | Conclusion | Role |
|---|---|---|---|---|---|
| 47393269373 | `build-dependencies.yml` | `69ac9a4` | 2026-12-04 18:01 | failure | legacy source of 9 packages |
| 47394950947 | `build-dependencies.yml` | `728fa92` | 2026-12-04 18:10 | failure | legacy source of 16 packages |
| 47397920938 | `build-dependencies.yml` | `8abcd99` | 2026-12-04 18:27 | failure | legacy source of 13 packages |
| 47423275878 | `build-dependencies.yml` | `7b99ddc` | 2026-12-04 20:54 | success | source of 12 packages |
| 47447450596 | `build-arm64.yml` | `73111b9` | 2026-12-04 23:31 | failure, at the verify step | compile, 104 tests, checkpoint |
| 47453272432 | `diagnose-test.yml` | `f5b8678` | 2026-12-05 00:17 | failure | packaging fix attempt |
| 47454957957 | `diagnose-test.yml` | `f6fd990` | 2026-12-05 00:31 | failure | packaging fix attempt |
| 47455807293 | `diagnose-test.yml` | `3689b9b` | 2026-12-05 00:38 | success | the tested MSI |

| Item | Value |
|---|---|
| MSI SHA-256 | `954d433310ae315072dfe5814f63d70c011c9c74cef7a69859b2bc8670b5e7ff` |
| Compiled checkpoint SHA-256 | `5D805F4B594E7E7EC13F9D16F928C2C0C4BB1D2F09D96D0D1A7C04952ABB41E1` |
| Compilation-inputs hash | `272687d28eb5c527c2abbc8cf1c7363fd434a75447bbb1ef2627ba2f1e43ee80` |
| Patch hash recorded in the checkpoint | `CB7FEC42336CA20CBC7A98C8A9A1998F0B3C782E0E75930CAF90FC4C693B29FA` |
| Upstream commit and tag object | `ff17eae15133515d7bf9031f47cc6be271b140ca`, tag object `3b511b2…` |
| vcpkg registry and Qt recipe | `a7ec8170916d8c01ce1efc151de2b36aec45702b`; tree `afa1f0a738df218e1e206f7de5dce8f2296a68a9` from `b08975f4fdf01ad9a5c08db8f1953a57d11e8b26` |
| vcpkg tool SHA-256 | `24812d9349972037c5cb5c21d535a7a86904845463eb16041bfbe6165dbc3ecf` |
| libp11 0.4.21 SHA-256 | `efdb523aef8613d447e6a2d38227d4b389866f4bcf4b503130acd7f759490847` |
| UpgradeCode | `{FD2FCCA9-BB8F-4485-8F70-A0621B84A7F4}` |
| Artifact expiry | checkpoint 2026-12-07; diagnostics 2026-12-19; dependency packages and source archives about 2027-01-03 |
| Reference repositories | `Dudiebug/nextclouddesktoparm` `ebeb1af4a0139e3e8f1f401cc740e2b89a747553`; `krotkeN/desktop` `35d2c5bd84e78628fb6daf9c58e73e17bcdf699a` and `4935933`; KDE Craft blueprints `0a90cd0` |

## Appendix B. Sources

- Qt, security advisory for CVE-2026-95620: https://www.qt.io/blog/security-advisory-cve-2026-95620
- Qt, list of known vulnerabilities: https://wiki.qt.io/List_of_known_vulnerabilities_in_Qt_products
- Qt 6.11.3 release announcement: https://www.qt.io/blog/qt-6.11.3-released
- Qt, security advisory for CVE-2026-105923: https://www.qt.io/blog/security-advisory-cve-2026-105923
- Qt, security advisory for CVE-2026-105925: https://www.qt.io/blog/security-advisory-cve-2026-105925
- Qt, security advisory for CVE-2026-107479: https://www.qt.io/blog/security-advisory-cve-2026-107479-integer-truncation-vulnerability-in-qtextcodec-conversion-functions-impacts-qt-framework
- Qt, advisory on Qt SVG marker handling: https://www.qt.io/blog/security-advisory-type-confusion-and-heap-buffer-overflow-vulnerability-in-qt-svg-marker-handling
- NVD, CVE-2026-6210: https://nvd.nist.gov/vuln/detail/CVE-2026-6210
- OpenSSL 3.5 vulnerabilities: https://openssl-library.org/news/vulnerabilities-3.5/
- OpenSSL release announcement: https://groups.google.com/a/openssl.org/g/openssl-announce/c/RjPdEDdZiiM
- Nextcloud Desktop issue 1677: https://github.com/nextcloud/desktop/issues/1677
