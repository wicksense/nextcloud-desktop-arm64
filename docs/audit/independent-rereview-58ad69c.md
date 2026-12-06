# Independent follow-up re-review: native Windows ARM64 candidate 47613580097 (source `58ad69c`)

**Date:** 2026-12-06
**Reviewer:** Claude (Opus 5.5), engaged by the repository owner for an independent, read-only re-review
**Baseline:** the original [independent audit](independent-audit-9a5dad7.md) of commit `9a5dad7`
**Subject:** the frozen candidate described in the [reviewer handoff](final-candidate-47613580097.md), together with the [remediation record](remediation.md), the [legacy-parser record](legacy-parser-remediation.md) and the [candidate receipt](candidate-47613580097.json)

## 1. Verdicts

| Intended use | Verdict | Deciding reason |
| --- | --- | --- |
| Isolated physical-device testing | **CONDITIONAL GO** | This MSI is safe to exercise on a disposable or re-imageable Windows ARM64 device with a disposable server account and synthetic data. A passing record for these bytes cannot authorize promotion, however, because N-01 requires a rebuild that will produce a different installer hash. |
| Personal production use | **NO-GO** | The application code is compiled without C++ unwind semantics (N-01). Sync, migration and Explorer integration have not been validated on a physical device (F-02, F-11). |
| Use with sensitive research data | **NO-GO** | The reasons are the same as for personal use. The bar is also higher, because the code most affected by N-01 is the local delete, move, mkdir and download error handling that protects data. |
| Public distribution | **NO-GO** | All of the above apply. In addition, the remediation's own parser patch breaks a documented legacy key layout (N-02), licence clearance is unfinished, and release approval is self-review by the sole maintainer. |

The remediation is substantial, and most of it holds up under independent checking.

- **Supply chain.** The dependency supply chain is now a signed, explicitly pinned and cryptographically verifiable graph. The hand-edited exception list is gone.
- **Payload.** The MSI ships only what it needs, every applicable image carries Control Flow Guard, and the installer no longer impersonates or silently replaces the official client.
- **Repository controls.** GitHub now enforces the protections that the release design depends on.
- **Correspondence.** The preserved installer corresponds exactly to the attested candidate commit.

Two defects introduced by the remediation itself, however, prevent any use beyond isolated testing.

- **N-01.** The flags that added Control Flow Guard to the application build also silently removed CMake's default MSVC options, including `/EHsc`. The whole application, including the Explorer shell extensions, was therefore compiled with only partial C++ exception support. The binaries confirm this.
- **N-02.** The new legacy-ciphertext parser hard-codes the desktop client's own IV length. As a result, it rejects every end-to-end-encryption private key that an early iOS client stored in the legacy format, which the official client accepts.

Both defects are straightforward to correct. N-01 needs a rebuild of the application only, because the sealed dependency packages are unaffected.

## 2. Exact identities, and the candidate commit versus later documentation commits

The installer was built once, in run 47613580097, from candidate source commit `58ad69c7e4fdbf6aca0075c1b596b1135c36c3f8` (#19).

- **Last implementation change.** That commit's tree differs from `6c647ea` (#18, "fix: deploy Qt Base catalogs and harden module linking") only by three added documentation files. `6c647ea` therefore carries the last implementation change.
- **Current `main`.** It is `0f25625` (#20, "docs: hand off the frozen verified ARM64 candidate"), which changes only `README.md` and files under `docs/`. Nothing in `0f25625` was built, tested or attested. The handoff document itself first appears in that documentation-only commit, not in the candidate.
- **Signatures.** All three commits carry signatures that GitHub reports as verified.
- **Usage.** The candidate should always be identified by `58ad69c` and run 47613580097, attempt 1, never by the current head of `main`.

| Item | Identity |
| --- | --- |
| Candidate build | Run 47613580097, attempt 1, `.github/workflows/build-arm64.yml`, `workflow_dispatch` on `refs/heads/main`, GitHub-hosted `windows-11-arm`, finished 2026-12-06T06:05:42Z |
| Candidate source | `58ad69c7e4fdbf6aca0075c1b596b1135c36c3f8`, whose implementation is identical to `6c647ea` |
| Upstream source | `nextcloud/desktop` v35.0.5 at `ff17eae15133515d7bf9031f47cc6be271b140ca`, plus five registered application patches |
| Outer artifact `native-arm64-installer` | 856,360,696 bytes, `sha256:a32eeeb4b0690f0ca7d7aa29fcd88e430a1ba55bb48a876698dcd15a3e9cf1f5` |
| Signed bundle `verified-build.zip` | 856,360,546 bytes, `f529ac9346f305ed6738e6ceb351bd222b9a8cf4b3d05bf3a53c1aca819f3281` |
| Installer `Nextcloud-35.0.5-Unofficial-arm64.msi` | 59,183,796 bytes, `ca3ca17e5d5efd5aec9c200520c1066229b4b86af08c5f2147dd0aa67fc69db8` |
| Diagnostics artifact `arm64-diagnostics` | 18,868,159 bytes, `sha256:8b55141a795d80822c2844a883c283f55e0cde22d5bee70c122e90f91011c4ee` (not separately signed) |
| Final attestation | 77017565, recorded in Rekor at 2026-12-06T06:07:01Z |
| Artifact expiry | 2027-03-06T05:32:38Z for both GitHub artifacts |
| Dependency seals | Run 47561503685 at `ffe2d33` (stages `base`, `full`, `icons`, `qml`); run 47543426472 at `91f47a6` (`base`); run 47542542734 at `bd5f232` (`foundation`, from `verify-dependency-packages.yml`) |

## 3. Method and limitations

### 3.1 Method

The review used the following sources:

- an isolated clone of the candidate commit
- a `git archive` of upstream `ff17eae`, plus upstream history up to master `6d11987`
- the preserved artifacts, which I compared with GitHub's server-side digests before extracting them with a path-validating extractor that rejects unsafe member names and special file types

Using my own code, I performed these checks:

- decoded the MSI's OLE streams, string pool and tables
- parsed every PE header and load configuration, and the ARM64 exception directory
- streamed the corresponding-source tarball against its inventory
- re-hashed all 136 entries of the bundle's `SHA256SUMS.txt`
- verified all seven Sigstore bundles: the six dependency seals and the final attestation

I re-read the repository's rulesets, release environment and Actions policy from the GitHub API, and I reviewed the following code:

- `stage-provenance.py`, `dependency-cache.py` and `publish.py`
- the publication workflow
- patch 0005
- the relevant upstream sources

To check the parser change, I modelled patch 0005's splitter in Python and checked its compatibility claims against public historical source of the Nextcloud iOS and Android clients, fetched read-only through the GitHub API. I also downloaded the three Qt security diffs from `download.qt.io` and compared them byte for byte with the repository's copies.

### 3.2 Limitations

1. **Parallel reviewers.** I launched four reviewers, covering the parser, the tests, Qt and promotion. All four stopped on service usage limits before reporting, so I completed every essential check myself. Where one of them had captured raw GitHub API responses, I re-fetched the same endpoints myself, and the results were identical.
2. **Sigstore verification.** The installed GitHub CLI (2.46.0) has no `attestation` command, and downloading a newer binary was refused by this session's safety policy. I therefore verified the Sigstore bundles with independent code against the public-good trusted root obtained from Sigstore's TUF CDN. I checked the hashes of the TUF metadata chain but not the TUF signatures, so trust in that root rests on TLS to the CDN.
   - My verification covered the DSSE signature, the Fulcio chain, certificate validity at the integration time, the Rekor entry contents, the inclusion proof, the signed checkpoint, the inclusion promise and the subject digests.
   - GitHub's own verification records inside the bundle agree with my results.
3. **Constraints observed.** I did not install or run the MSI, use a physical device, trigger any build, change any setting or publish anything.
4. **Dependency vulnerabilities.** For dependencies other than Qt, the review was limited to checking that OpenSSL and SQLite are current. The other ports were not reviewed for advisories.
5. **Mobile-client history.** Evidence about earlier mobile-client formats comes from public source at sampled commits. I did not identify the exact commit where the iOS writer changed delimiter, and I examined no real user records.

## 4. Verification results

### 4.1 The preserved installer is exactly the reviewed candidate (brief item 10)

Five independent chains bind the preserved MSI to commit `58ad69c`:

1. **The attestation.** Attestation 77017565 is cryptographically valid by every check listed in §3. Its certificate identifies:
   - signer workflow `build-arm64.yml@refs/heads/main`
   - source digest `58ad69c`
   - invocation `47613580097/attempts/1`
   - a GitHub-hosted runner
   - a `workflow_dispatch` trigger

   The certificate's subject is the bundle digest `f529ac…`, which equals the preserved `verified-build.zip`, and that file is the sole member of the outer artifact whose digest GitHub records as `a32eee…`.
2. **The bundle checksums.** Inside the bundle, all 136 entries of `SHA256SUMS.txt` match. No member is unlisted, and the MSI's digest `ca3ca17e…` appears both there and among the provenance subjects.
3. **The corresponding source.** The orchestration subtree of `corresponding-source.tar.gz` is byte-identical to the 111 files tracked at `58ad69c`. The client subtree equals upstream `ff17eae` with the five registered patches applied.
4. **The job log.** The build job's log records the checkout of `58ad69c`.
5. **The version strings.** The payload reports version 35.0.5 and Qt 6.11.3, as the source pins require.

I found no gap in any of these chains.

### 4.2 Dependency attestations and the 39 packages (item 2)

**The six seals.** All six seal statements verify. Each certificate names the expected workflow at `refs/heads/main`, the expected source commit, attempt 1, a GitHub-hosted runner and a `workflow_dispatch` trigger. The build's restore record lists 118 entries, 39 binary packages and 79 source archives. Each matches exactly one sealed output in its name, ABI hash, artifact ID, outer artifact digest and inner package digest. All six stages share one sealed toolchain identity, which equals the candidate build's compiler identity. The build ran in binary-cache-only mode, so no source fallback was possible.

**How the consumer checks the seals.** The consumer code in `dependency-cache.py` performs these checks:

- It selects producers only from the explicit lock in `config/dependencies.lock.json`.
- It requires each producer run to be on the default branch at the locked commit.
- It requires a unique, successful stage job in the run's latest attempt.
- It requires the signed statement's identity to equal that run and attempt.
- It verifies the Sigstore bundle against the signer workflow, the full ref and the exact source digest, and denies self-hosted runners.
- It re-checks every artifact digest and every extracted package digest.

Together, these checks resolve F-03 and F-04 as the original audit framed them.

**The 24 foundation packages.** One provenance property is weaker than the rest, and it should be stated plainly. Twenty-four of the 39 binary packages, including OpenSSL 3.5.10, SQLite 3.54.1 and zlib, were compiled in job 145718903577 of run 47534529753. That run as a whole concluded as a failure, because a later Qt patch step was rejected before Qt was compiled. These packages enter through the `foundation` statement that `verify-dependency-packages.yml` signed at `bd5f232`. That statement records the job, the transcript digest and per-package checks of the original compilation.

This is deliberate, signed, per-package evidence of successful compilation rather than a hand-edited exception list, and I consider it acceptable. Even so, it replaces the property "built by a successful run" with "built by a successful job in a run that later failed".

### 4.3 Qt 6.11.3 and the security backports (item 3)

**Version and patches.** The shipped `Qt6Core.dll` identifies itself as Qt 6.11.3. The three official diffs named in [`patches/manifest.json`](../../patches/manifest.json), which I downloaded from `download.qt.io` during this review, are byte-identical to the repository copies:

| Diff | SHA-256 |
| --- | --- |
| `CVE-2026-116337-qtbase-6.11-0001` | `2a5cc5a0…` |
| `CVE-2026-116337-qtbase-6.11-0002` | `ea58081d…` |
| `CVE-2026-123706-qtdeclarative-6.11` | `349aac40…` |

**Binding to the shipped binaries.** Each Qt-producing seal records `securityPatchesSha256 = 6ef7957d…`, which is the SHA-256 of `patches/manifest.json` at both producer commits. Between those commits and `58ad69c`, the following are all unchanged:

- the dependency patch set (Nextcloud's retained HSTS patch and the three diffs)
- `config/qt-security.json`
- `scripts/prepare-qt-overlays.py`

`prepare-qt-overlays.py` checks each patch's hash, copies it into the overlay port directory and appends it to the recipe's patch list, so vcpkg's ABI hash covers those bytes. The final build restored Qt by that ABI hash in binary-cache-only mode. The shipped Qt binaries are therefore bound to exactly these patch bytes.

**Limitations.** I did not independently re-derive the remediation's claim that twenty further downloaded backports are already contained in v6.11.3, nor its applicability reasoning for CVE-2026-15037.

**Other components.** For the two most security-critical non-Qt components, the shipped versions are current:

- **OpenSSL 3.5.10.** The binary's own version string dates it 1 December 2026. It is the fix release named by OpenSSL's November advisories for the 3.5 series ([3.5 vulnerabilities](https://openssl-library.org/news/vulnerabilities-3.5/)).
- **SQLite 3.54.1.** It was released on 16 October 2026, and its only fix, a heap overflow, affects 32-bit builds only ([Phoronix](https://phoronix.com/news/SQLite-3.54-Released)).

**Status.** F-06 is resolved.

### 4.4 The legacy encryption parser patch (item 4)

**The upstream defect.** Before the `|` delimiter was adopted, legacy records separated their Base64 fields with the literal string `fA==`, which is the Base64 encoding of `|`. Upstream's `oldCipherFormatSplit` splits on every occurrence of that string. When a field's own final quartet happens to be `fA==`, the split misaligns and decryption fails. In my model this affected about 0.5% of legacy desktop-format private keys (10 of 2,000). Upstream master `6d11987` still contains the same splitter.

**What patch 0005 changes.** It replaces the splitter with a validator that does the following:

- It considers only the two positions at which the first `fA==` can legitimately occur.
- It tries at most two IV widths, padded and unpadded.
- It requires canonical Base64, a full 16-byte tag in the first field and the exact legacy IV length.
- It treats everything after the IV as the salt.
- It returns nothing unless exactly one interpretation is valid.

The patch also adds minimum key lengths before the OpenSSL calls: 32 bytes for private-key AES-256 and 16 bytes for symmetric AES-128.

**My assessment against the brief's questions:**

- **Authentication is preserved.** The GCM operations are byte-identical to upstream. The new 16-byte floor on the ciphertext field closes upstream's acceptance of truncated tags when that field decodes to fewer than 16 bytes. That gap had no practical impact, because only empty plaintext could result from it. The salt remains unauthenticated, as before; a wrong salt yields a wrong key and therefore a tag failure.
- **Malformed input fails closed before decryption.** The work is linear in input length, with at most four structural candidates. The delimiter reasoning is correct, because canonical Base64 can contain `fA==` only as a field's final quartet. My model of the patched splitter recovered the IV and salt of 2,000 of 2,000 synthetic desktop-format records, including those in which the salt or the ciphertext ends in `fA==`.
- **The key-length guards change nothing for valid keys.** They remove upstream out-of-bounds reads: the original tests used the three-byte key `foo`. Production callers pass 32-byte PBKDF2 outputs and 16-byte metadata keys, and longer buffers keep their earlier prefix behaviour.
- **The regression tests are deterministic.** They use fixed public vectors and no randomness. They passed natively, both in diagnostic run 47590929441 and in the candidate's full suite.
- **Backward compatibility is not preserved for all legacy writers.** See N-02.

**The compatibility gap.** The patch hard-codes a 12-byte IV for legacy private keys, which matches only the desktop client's own writer. The encrypted private key, however, is stored on the server and shared by every client of an account. The public `nextcloud/ios` sources from 2017-10-30 to at least 2018-06-26 (sampled commits `f0aab69`, `05c4c46`, `9c01507`, `8b4d19a` and `ac00435`) show that era's iOS writer:

- defines `IV_DELIMITER_ENCODED` as `fA==` and `AES_IVEC_LENGTH` as 16
- writes the private key as `base64(ciphertext‖tag) fA== base64(16-byte IV) fA== base64(40-byte salt)`

By 2020-07-17 the iOS writer had switched to `|`. Upstream desktop decrypts the legacy iOS layout, which in my model succeeded for 1,981 of 2,000 records and failed only through the same suffix collisions. The patched parser rejects all of them (0 of 2,000), so an affected user's correct passphrase is refused in a loop.

The Android client's legacy writer took its IV from the cryptographic provider's GCM default, which I did not verify. Android's current writer uses 16-byte IVs, but it also uses the unambiguous `|` delimiter, so it is unaffected.

The remediation record is candid that its compatibility claims "concern the documented writer layouts", meaning the desktop's own, but the brief's backward-compatibility requirement covers records a desktop client must read.

### 4.5 Upstream tests: skips and expected failures (item 5)

**Totals.** All 104 CTest executables passed. The complete `LastTest.log` (128,098,807 bytes, SHA-256 `8aabf21d…`, preserved with an API-matched artifact digest) records these QtTest totals:

| Outcome | Count |
| --- | --- |
| Passed | 1,623 |
| Failed | 0 |
| Skipped | 18 |
| Blacklisted | 0 |
| Expected failures (XFAIL) | 34 |

**Every outcome traces to upstream.** Each skip and expected failure corresponds to a `QSKIP` or `QEXPECT_FAIL` statement already present in upstream `ff17eae`. The repository contains no test exclusion list, no `BLACKLIST` file, no `ctest -E` filter and no modified test source other than patch 0005's additions and its six corrected fixture keys. These are legitimate upstream outcomes, not newly suppressed failures.

**Qualifications.** Four points qualify the result:

1. **Cloud Files coverage is narrower than the pass count suggests.** 22 of the 34 XFAIL records come from `TestSyncCfApi`. All 14 of that test's `QEXPECT_FAIL` sites use `Abort`, so each one ends its test function at that point.
2. **Two skips come from this repository's build environment.** `TestChecksumValidator::testMd5Calc` and `testSha1Calc` skip because [`scripts/common.ps1`](../../scripts/common.ps1) removes `Git\usr\bin`, the directory that provides `md5sum` and `sha1sum`, from `PATH`. Upstream's tests themselves do not cause these skips. The skips are harmless, but the receipt describes all 18 as upstream skips (N-04).
3. **One QML skip depends on the offscreen platform.**
4. **Two JUnit outputs are truncated.** Those for `SyncEngineTest` and `DatabaseErrorTest` are cut short, but the complete log covers both.

No gate checks the expected skip and XFAIL counts. While the complete log is retained, that is a reviewer burden rather than a defect.

### 4.6 Installer contents, architecture and mitigations (item 6)

**Payload and mitigations.** The MSI installs 1,653 files, including 122 PE images. Every image has these properties:

- It is ARM64 (machine `0xAA64`).
- It has ASLR, high-entropy ASLR and DEP.

121 of the 122 images also have Control Flow Guard. The exception is `icudt79.dll`, which holds only ICU data and contains no code. The three embedded custom-action DLLs are ARM64 with CFG (DllCharacteristics `0x4160`). None of the test frameworks, designer modules, QML debugging plugins or build tools listed in F-09 ship. The offscreen platform plugin, OpenSSL's `legacy.dll` provider and Microsoft's `dxcompiler.dll`/`dxil.dll` are still present, and the remediation records each of them as a deliberate choice.

**Runtime completeness.** The static import closure is complete: every import resolves to a payload file or to a Windows component, and the MSVC runtime is deployed app-local. Dynamic Qt plugin and QML loading was exercised only by hosted offscreen start-up, which remains a device-test item.

**Exception handling.** These mitigation results are sound, but N-01 shows that the same build change removed C++ exception unwinding from the application code.

### 4.7 Installer isolation, upgrade identity, migration and runtime completeness (item 7)

**What the MSI tables show.** The installer now has its own identity:

| Property | Value |
| --- | --- |
| Product name | `Nextcloud (Unofficial ARM64)` |
| Manufacturer | `wicksense (unofficial ARM64)` |
| UpgradeCode | `{F8329966-FE03-578F-8D96-740A78CDAEBC}` |
| `ALLUSERS` | 1 |
| `SKIPAUTOUPDATE` | 1 |

The Upgrade table does three things:

- It upgrades earlier builds of this product only.
- It detects newer builds of this product and blocks downgrades through a launch condition.
- It detects the official UpgradeCode `{FD2FCCA9-…}` without acting on it (attributes 258).

A second launch condition refuses installation while the official MSI or a legacy NSIS client is present. `ExecNsisUninstaller` is still defined but is no longer scheduled.

**Status.** The original concerns about impersonation and silent replacement in the forward direction are therefore resolved at the MSI level.

**What remains, and what needs the device.** Several things are unresolved:

- **Shared application identity.** The application name and profile, the `nc://` URL handler, the shell-extension COM classes and the Explorer navigation-pane identity are all still shared with the official client.
- **Unguarded reverse direction.** The official installer cannot detect this product. A user can therefore install the official client on top of this build, creating competing registrations.
- **Shared names at uninstall.** This build's uninstall-time actions operate on names that the official client also uses. `RemoveNavigationPaneEntries` is called with the argument `Nextcloud`, and the `RegistryCleanup` VBScript runs as an immediate action whose failures are ignored. In the reverse-installation case, uninstalling this build may therefore remove state that belongs to the official client.
- **Migration.** Migration of an existing official profile, sync journal and placeholder folder, after the required explicit uninstall, is untested.
- **Upstream script actions.** The `EnsureACL` JScript action, which runs as LocalSystem, and the VBScript action are retained from upstream unchanged.

**Distribution.** Public distribution would still require a trademark review, because the product name contains "Nextcloud".

### 4.8 Repository protections, mandatory approval and exact-candidate promotion (item 8)

**Repository settings.** I re-read the settings during this review.

- **`main` branch ruleset 28819201** (active, no bypass actors). It blocks deletion and force-pushes. It requires signed commits, pull requests with resolved review threads and dismissal of stale reviews, and a strict `portable` status check from GitHub Actions. The required approval count is zero, which is unavoidable with a single maintainer.
- **Tag ruleset 28819204.** It forbids creating, updating or deleting `refs/tags/main`.
- **Tag ruleset 28819205.** It forbids updating or deleting `refs/tags/v*-arm64-*`.
- **`release` environment.** It requires `wicksense` as reviewer, with `prevent_self_review: false`, administrator bypass disabled and deployments limited to `main`.
- **Actions policy.** Only GitHub-owned actions are allowed, SHA pinning is enforced and default tokens are read-only.
- **Release state.** There are no releases, and immutable releases are disabled.

**The publication path.** [`publish.py`](../../scripts/publish.py) promotes only exact, approved candidate bytes, and its checks hold up. It requires all of the following:

- `releaseApproved` in the version lock, and an approval file that pins the candidate run, attempt, commit, bundle digest, installer digest and upstream commit
- a device-validation record for the same installer digest
- the original audit's exact digest
- the protected environment, and a `main` that has not advanced during review
- a candidate that ran `workflow_dispatch` on `main` at a verified-signed commit that is an ancestor of the approval commit
- a unique, unexpired artifact whose digest matches, holding a bundle whose digest matches
- an attestation whose invocation equals the approved run *and* attempt
- policy files whose digests equal those recorded in the bundle

It then tags the candidate commit rather than the approval commit.

**Gaps.** I found no bypass. Four gaps remain, of which only the first is new:

- `POLICY_INPUTS` omits `scripts/deploy-qt-translations.ps1` (N-05).
- Approval is self-review by the sole maintainer, who as administrator can also change the settings.
- Published release assets would not be immutable.
- Two-factor authentication on the owning account could not be checked.

Both release flags remain `false`, so nothing can be published today.

### 4.9 Final attestation, checksums, SBOM, source and licensing (item 9)

**Checksums and SBOM.** The attestation and the checksums verify as described in §4.1. The CycloneDX 1.6 SBOM validates against the schema carried in the bundle with no errors, and covers all 122 runtime images and 1,653 payload files.

**Corresponding source.** The corresponding-source tarball contains 6,944 regular files, which match `source-inventory.json` exactly, with nothing missing, extra or different. It also contains three symbolic links: two macOS-only headers whose targets use Windows separators, and one theme icon alias.

**Licensing.** Of the SBOM's 2,057 components, only seven carry licence fields. Licence information therefore lives mainly in the retained supplier SPDX documents and notice files.

**Status.** That is adequate evidence for evaluation. It is not yet a cleared licence inventory for distribution.

## 5. Disposition of the original findings

| Finding | Disposition | Basis |
| --- | --- | --- |
| F-01 (High) GitHub enforced none of the release controls | **Resolved** | Rulesets, release environment and Actions policy are enforced (§4.8). The residual is inherent to a single maintainer: self-approval, administrator control of settings, mutable release assets and unverifiable 2FA. |
| F-02 (Medium) Data-protecting behaviour untested beyond hosted tests | **Awaiting physical-device testing** | Hosted evidence is now complete and honest (§4.5). Login, credential storage, live sync, VFS placeholders and Explorer integration, migration, interruption and data-preserving uninstall remain untested, and N-01 means they must be tested on a rebuilt binary. |
| F-03 (Medium) Packages from failed runs via an exception list | **Resolved** | The exception list is gone; producers are explicitly locked, and all six seals and 118 entries verify (§4.2). The 24 foundation packages come from a successful job in a later-failed run, admitted by a signed per-package statement. |
| F-04 (Medium) Cache enabled persistent, silent poisoning | **Resolved** | The consumer requires a signed, identity-pinned statement per stage and re-checks every digest (§4.2). The residual is hardening only (N-03); a compromised producer job remains a trust boundary, as for any source build. |
| F-05 (Medium) No bundle, SBOM, attestation or durable source; public install instructions | **Partially resolved** | The bundle, SBOM, attestation and complete source exist and verify, and the README no longer recommends installation (§4.9). The artifacts expire on 2027-03-06 and licence clearance is incomplete; both matter for distribution only. |
| F-06 (Low) Qt 6.11.2 lacked the 6.11.3 fixes | **Resolved** | Qt 6.11.3, the three official post-release diffs (verified byte for byte) and the HSTS patch are in place, and the shipped binaries are bound to them (§4.3). Non-Qt ports other than OpenSSL and SQLite were not reviewed. |
| F-07 (Low) A tag named `main` passed branch gates | **Resolved** | Full-ref conditions and exact source-digest verification are in place, together with tag ruleset 28819204. |
| F-08 (Low) Attestations did not distinguish approved builds | **Resolved** | Promotion pins run, attempt, commit and both digests, and the handoff documents verification with `--source-digest`. Candidate builds started by `check-upstream.yml` are still attested by the same signer workflow, so a verifier must pin the source digest. |
| F-09 (Low) Test and development components shipped | **Resolved** | A deployment closure replaces the blanket copy. No test, designer, debugging or build-tool component ships; the offscreen plugin, legacy provider and shader compiler are retained deliberately (§4.6). |
| F-10 (Low) 42 images lacked CFG | **Resolved** | 121 of 122 images and all three custom actions have CFG; the remaining image is data-only (§4.6). The flags used to achieve this caused N-01. |
| F-11 (Low) Presented as, and replaced, the official product | **Partially resolved; awaiting physical-device testing** | MSI identity and the forward-direction guard are corrected. Application identity is still shared, the reverse direction is unguarded and migration is untested (§4.7). |
| F-12 (Low) Unchecked WiX string replacements | **Resolved** | `transform-wix.py` asserts exact match counts and shapes and fails otherwise. The upstream JScript and VBScript custom actions are kept unchanged, so the VBScript action remains exposed to Microsoft's announced removal of VBScript. |
| F-13 (Low) Candidate automation would loop | **Resolved (not yet observed in operation)** | Reservation branches and deduplication are in place and PR creation is enabled. No scheduled run has exercised the path. |
| F-14 (Low) README inaccuracies | **Resolved** | The README states evaluation-only status, five application patches and the dependency patches. The receipt's "18 upstream skips" wording is a minor residual (N-04). |
| F-15 (Info) Dependency completion built the newest `main` | **Resolved** | The completion workflow only reports, and producers are selected explicitly. |
| F-16 (Info) Runner paths embedded | **Unresolved (accepted)** | No change was made, and none is needed. |
| F-17 (Info) OpenSSL default configuration directories | **Unresolved (accepted)** | Unchanged; these locations are within administrator trust. |

## 6. New defects introduced during remediation

### N-01 (Medium): the CFG flags removed MSVC's default C++ exception handling from the entire application

**Cause.** To add Control Flow Guard, [`scripts/build-arm64.ps1`](../../scripts/build-arm64.ps1) (lines 96–98) passes `-DCMAKE_C_FLAGS=/guard:cf` and `-DCMAKE_CXX_FLAGS=/guard:cf`, together with the three linker variables, on the CMake command line. A cache value supplied this way replaces the defaults that CMake would otherwise initialize, rather than adding to them. The application build therefore lost `/DWIN32 /D_WINDOWS /GR /EHsc`.

**Evidence.**

- **Build configuration.** The candidate's `CMakeCache.txt` records `CMAKE_CXX_FLAGS=/guard:cf`, whereas the original audit's build recorded `/DWIN32 /D_WINDOWS /GR /EHsc`.
- **Compiler warnings.** The build log contains five warnings C4530 ("C++ exception handler used, but unwind semantics are not enabled"). They come from `CfApiShellExtensions` (`dllmain.cpp` and `customstateprovider.cpp`), `NCOverlays`, `NCUtil` and `nextcloudcmd`. In other translation units, Qt's headers suppress C4530, so the absence of a warning there means nothing.
- **Binary comparison.** I counted, in each image's ARM64 exception directory, the functions whose unwind data names `__CxxFrameHandler3`. These are the functions that run C++ destructors or catch handlers during unwinding.

| Image | Original audit's MSI | Candidate |
| --- | --- | --- |
| `nextcloudsync.dll` | 1,650 | 44 |
| `nextcloud.exe` | 2,402 | 9 |
| `nextcloud_csync.dll` | 338 | 27 |
| `CfApiShellExtensions.dll` (loaded by Explorer) | 92 | 60 |
| `NCOverlays.dll` (loaded by Explorer) | 21 | 7 |
| `NCContextMenu.dll` (loaded by Explorer) | 8 | 5 |
| `Qt6Core.dll` (control) | 3,328 | 3,332 |

**What the comparison shows.** The dependency packages, which vcpkg builds with its own `/EHsc` plus the appended `/guard:cf`, are unaffected. This fits two further observations:

- **Remaining handlers.** The handlers that remain in the application belong to functions that contain explicit `try` blocks.
- **Unchanged stack size.** The executables' 1 MiB stack reserve is unchanged. The only linker default lost was `/machine:ARM64`, which the linker infers anyway.
- **No dependence on the dropped macros.** No upstream source under `src/` or `shell_integration/` tests `WIN32` or `_WINDOWS`.

**Impact.** Without any `/EH` option, MSVC supports C++ exceptions only partially. As Microsoft's documentation for `/EH` states:

- Automatic objects outside `try` blocks are not destroyed when an exception passes through their frame.
- `catch(...)` also receives asynchronous structured exceptions, such as access violations.

This is not merely theoretical for this client:

- **Expected exceptions on data-handling paths.** Upstream deliberately wraps `std::filesystem` and permission checks in `try`/`catch` on data-handling paths. These include the local delete, mkdir and move jobs in `propagatorjobs.cpp` and the download job in `propagatedownload.cpp`, with 24 `catch(...)` sites under `src/` in all. On those paths, filesystem errors are expected on Windows, for example access denied, long paths or reparse points.
- **Partial clean-up.** When such an exception propagates, intermediate application frames now skip their destructors. That leaks memory and handles, and can leave RAII-managed state such as locks or database statements unreleased.
- **Swallowed faults.** The `catch(...)` handlers, both in the sync engine and in COM entry points of the Explorer-hosted extensions, can now swallow genuine memory faults. The process then continues in a corrupted state instead of failing fast, inside `explorer.exe` in the case of the extensions.

**Why the tests did not catch it.** The upstream suite passes because the tests were compiled the same way and rarely exercise exceptional paths.

**Correction.** Restore the defaults while keeping CFG, for example by passing `"/DWIN32 /D_WINDOWS /GR /EHsc /guard:cf"`, or by adding `/guard:cf` through `add_compile_options` or a `CMAKE_CXX_FLAGS_INIT` that CMake extends rather than replaces. Then rebuild the application only; the sealed dependency lock can be reused unchanged.

A concrete regression guard would be either of these:

- assert that the application's `compile_commands.json` contains `/EHsc`
- assert that `nextcloudsync.dll` still uses `__CxxFrameHandler3` on the order of a thousand functions

The rebuilt installer will have new digests, so device validation and approval must follow the rebuild.

### N-02 (Low; Medium for affected accounts): the legacy parser rejects iOS-era private keys that upstream accepts

The details and evidence are in §4.4.

**Impact.** The failure is closed, with no effect on confidentiality or integrity. A user whose server-stored private key was first created by an iOS client of roughly 2017–2018 vintage, and never re-encrypted since, cannot unlock end-to-end encryption on this build, although the official desktop client can. The passphrase prompt repeats, which could tempt the user into resetting end-to-end encryption.

**Correction.** Accept both 12- and 16-byte IVs for legacy private keys, keeping the exactly-one-interpretation rule, and add an iOS-layout regression vector.

### N-03 (Low): two hardening gaps in seal verification, neither affecting this candidate

**The two gaps.**

1. **Self-declared origin.** Both `stage-provenance.py seal()` and the restoring consumer accept an output's `origin.run` exactly as the producer job declared it. They check only that the named artifact belongs to that run, so a producer job could name an artifact from any run in the repository.
2. **Attempt in the certificate.** `verify_attestation` compares the certificate's invocation without its `/attempts/N` suffix. The attempt is enforced instead through the signed statement's identity, which must equal the run's latest attempt, and through the uniqueness of the seal artifact.

**Why the impact is low.** Neither gap gives an attacker more than control of a producer job already gives. In this candidate, all seven certificates name attempt 1, and the only foreign origins are the 24 foundation packages that the foundation statement is designed to declare.

**Correction.** Restricting origins to the verification workflow or to locked runs, and comparing the full invocation, would close both gaps cheaply.

### N-04 (Info): two of the "upstream" skips are caused by this repository's build environment

The md5 and sha1 checksum tests skip because the PATH filter in `scripts/common.ps1` removes the tools they need (§4.5). The receipt and remediation text should say so.

### N-05 (Info): the publisher's policy list omits one packaging script

`POLICY_INPUTS` in `publish.py` does not include `scripts/deploy-qt-translations.ps1`, which was added in #18. Promotion still pins the exact bundle and installer bytes. The only consequence is that a later edit to that script would not block promotion of an older candidate built under different policy.

## 7. Prioritized remaining blockers

1. **Rebuild the application with `/EHsc` restored (N-01).** This blocks every use beyond isolated testing. Add a regression guard, reuse the sealed dependency lock, and produce and attest a new candidate.
2. **Fix legacy private-key IV handling (N-02) in the same rebuild.** Add an iOS-layout test vector. This is required before distribution, and before personal use if the account uses end-to-end encryption with a key of uncertain origin.
3. **Run the device checklist in [`docs/testing.md`](../testing.md) on the rebuilt installer, using disposable data and accounts first (F-02, F-11).** The run should cover:
   - the explicit switch from an official x64 installation and back
   - the unguarded reverse installation
   - Explorer integration and VFS placeholders
   - end-to-end encryption
   - data-preserving uninstall

   Record the result against the new installer digest, as `publish.py` requires.
4. **Settle the distribution-only items.** These are licence clearance beyond the seven licensed SBOM components, durable availability of the corresponding source (a release would carry the bundle), trademark review of the product name, and whether to enable immutable releases.

## Appendix A. Evidence identifiers

**Bundle and logs.** These identifiers come from the signed bundle and the preserved logs:

| Item | Identifier |
| --- | --- |
| Final attestation bundle | `attestation-77017565.sigstore.json`, SHA-256 `a21c8c01304c9c1889a93b10fcf12181701dc03ddc13c0913fc6263a4d6a5b9b` |
| Dependency namespace | `102b94f44d3aa4dbbd1d06fd` |
| Producers' patch-manifest digest | `6ef7957dd403014465b5f87491aaf48c960c9ec192f9831d6ad6dfae3347f6f4` |
| `sbom.cdx.json` | `800e1f1105f62d1e9b9dd5692697901878b1f51687e290ecf9617108ac105630` |
| `corresponding-source.tar.gz` | `ef5d8a3ed23b669ba40786049bd31c3414917687c068c1168c117ca994181108` |
| `provenance.json` | `0db6fca282dd7243426d1465907dc11369019534863b44e425452f6cb3d2bd7b` |
| Complete test log `LastTest.log` | `8aabf21d511967f5d7983d923d7236d1ece5388b70accf4b4cbea9cd11d3c334` |
| Baseline for the N-01 comparison | Payload of the MSI examined in the original audit (diagnostic run 47455807293, repackaging the checkpoint of run 47447450596); its `CMakeCache.txt` comes from the preserved diagnostics of run 47447450596 |
| iOS sources consulted (`nextcloud/ios`) | `iOSClient/Security/NCEndToEndEncryption.m` at `ac004359470cd0339e1e3c884661208258c53c22` (2018-06-26), with the four earlier samples cited in §4.4; `cb48ae34291917f2735f97d47bb2962e3049657f` (2020-07-17, `|` delimiter); `iOSClient/Networking/E2EE/NCEndToEndEncryption.m` at `7119755a7e3a921aaab1d5939bbaa8d11b76657f` (2023-01-18) and on current master |
| Android sources consulted (`nextcloud/android`) | `EncryptionUtils.java` at tags `stable-3.3.0`, `stable-3.10.0` (`fA==` delimiter, IV from the provider default) and `stable-3.14.0` (`|` delimiter); current `CryptoHelper.kt` |

**Analysis scripts.** I wrote the following scripts for this review. They were kept in the session's temporary workspace and are not part of the repository:

- an independent Sigstore v0.3 bundle verifier
- an ARM64 exception-directory handler counter that resolves import thunks to `VCRUNTIME140.dll!__CxxFrameHandler3`
- a model of patch 0005's splitter alongside upstream's
- a streaming source-tarball comparator
- a restore-record cross-checker

The method each one implements is described where its result is used above.
