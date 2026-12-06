# Superseded candidate: preserved independent-review evidence

**Superseded for production by the N-01/N-02 remediation. Do not use this MSI for
production or as the replacement candidate's device-validation result.** The
[re-review](independent-rereview-58ad69c.md) demonstrated missing application
exception unwinding and historical iOS private-key incompatibility. Its exact
bytes and the historical verification receipt below remain preserved;
[current corrective work](n01-n02-remediation.md) requires a new installer.


Verified on 2026-12-06. **Evaluation candidate only: no production or release
approval.** Implementation is frozen at
`58ad69c7e4fdbf6aca0075c1b596b1135c36c3f8`. Subsequent handoff-documentation
edits do not change the candidate. No new build or publication is required to
review these exact bytes. The original [audit](independent-audit-9a5dad7.md) remains
unchanged; the current finding-by-finding disposition is in
[remediation.md](remediation.md#findings-decisions-and-verification).

## Exact candidate and preservation

[Run 47613580097, attempt 1](https://github.com/wicksense/nextcloud-desktop-arm64/actions/runs/47613580097)
succeeded. Native `windows-11-arm` job **145968544670** ran from
05:32:40 to 06:06:41 UTC; separate Ubuntu attestation job **145976990317**
finished at 06:07:04 UTC. Attestation **77017565** signs the inner
`verified-build.zip`, not the GitHub artifact wrapper and not the MSI directly.
The orchestration commit has a verified GitHub commit signature.

| Preserved object | ID / bytes | SHA-256 |
| --- | --- | --- |
| `native-arm64-installer` complete GitHub ZIP | artifact **15973074440**; 856,360,696 | `a32eeeb4b0690f0ca7d7aa29fcd88e430a1ba55bb48a876698dcd15a3e9cf1f5` |
| Inner `verified-build.zip` | attestation **77017565**; 856,360,546 | `f529ac9346f305ed6738e6ceb351bd222b9a8cf4b3d05bf3a53c1aca819f3281` |
| `arm64-diagnostics` complete GitHub ZIP | artifact **15973731530**; 18,868,159 | `8b55141a795d80822c2844a883c283f55e0cde22d5bee70c122e90f91011c4ee` |
| **`Nextcloud-35.0.5-Unofficial-arm64.msi`** | **59,183,796** | **`ca3ca17e5d5efd5aec9c200520c1066229b4b86af08c5f2147dd0aa67fc69db8`** |

Both hosted artifacts expire **2027-03-06T05:32:38Z**. Their complete ZIPs, inner
bundle, exact MSI, Sigstore bundle, trusted-root snapshot, online/offline verification
outputs, job/API evidence, inspection results and local verification transcript are
preserved under local `.work/output/candidate-47613580097/`. No artifact content
was edited or repackaged. The root-level MSI is a hard link to the identical
extracted evidence file. `PRESERVED-SHA256SUMS.txt` inventories the local handoff.

The [machine-readable receipt](candidate-47613580097.json) records identifiers,
important internal hashes, test exceptions, dependency seals and limitations.
The [preservation register](baseline-preservation.json) links this candidate to
the previously preserved installer, checkpoints, dependencies and before/after
parser diagnostics. Those older artifacts remain historical evidence, not the
MSI to test now. All **39 binary packages and 79 source archives** were rehashed
locally, including their inner members; no missing package or digest mismatch
was found. All six dependency-stage signatures were independently reverified.

These copies survive Actions retention, but are on the same VM. Make an independent
offline backup of the handoff directory and the earlier dependency-preservation
directories. This is not a permanent public source offer or a GitHub release.

## Cryptographic verification

Official GitHub CLI **2.106.1** verified the final Sigstore signature, certificate
identity, transparency evidence and subject digest online. Verification with the
saved Sigstore bundle and trusted-root snapshot also passed without fetching the
attestation. The certificate identifies GitHub-hosted runners, repository ID
`1483395943`, owner ID `260285560`, `workflow_dispatch`, full main ref and exact
source/workflow digest. Both certificate and statement identify:

```text
https://github.com/wicksense/nextcloud-desktop-arm64/actions/runs/47613580097/attempts/1
```

From the preserved candidate directory, reproduce the strict identity check with
a current official GitHub CLI that supports these flags:

```bash
gh attestation verify verified-build.zip \
  --repo wicksense/nextcloud-desktop-arm64 \
  --signer-workflow wicksense/nextcloud-desktop-arm64/.github/workflows/build-arm64.yml \
  --source-ref refs/heads/main \
  --source-digest 58ad69c7e4fdbf6aca0075c1b596b1135c36c3f8 \
  --deny-self-hosted-runners \
  --predicate-type https://slsa.dev/provenance/v1 \
  --format json
```

For the preserved-evidence verification, add:

```bash
  --bundle attestation-77017565.sigstore.json \
  --custom-trusted-root trusted-root.jsonl
```

Also check the invocation above in `verificationResult.statement.predicate.runDetails.metadata.invocationId`
and `verificationResult.signature.certificate.runInvocationURI`. Online lookup
additionally checks that the current repository name still identifies this
repository; offline certificates describe identity at signing time.

Artifact retrieval, if the local copy is unavailable before expiry:

```bash
gh api repos/wicksense/nextcloud-desktop-arm64/actions/artifacts/15973074440/zip > native-arm64-installer.artifact.zip
gh api repos/wicksense/nextcloud-desktop-arm64/actions/artifacts/15973731530/zip > arm64-diagnostics.artifact.zip
sha256sum native-arm64-installer.artifact.zip arm64-diagnostics.artifact.zip verified-build.zip
```

First compare the wrapper hashes above, inspect the wrapper's single member,
and extract `verified-build.zip`. Inspect the inner ZIP for absolute paths,
traversal, backslashes, colons, duplicate case-folded names and special file types
before extraction into an empty directory. The inspected candidate has **137
regular ZIP members**, **136** of which are covered by `SHA256SUMS.txt`; the
remaining member is that checksum list itself. Every listed hash and exact
membership check passed. After safe extraction, reproduce the content check:

```bash
sha256sum --check SHA256SUMS.txt
```

The enclosing signature authenticates the checksum list too. All **135** subjects
in the internal provenance document match the same bytes. The internal
`provenance.json` is an unsigned facts document authenticated by the enclosing
signed ZIP. Its legacy `checkpoint` field is run-local compilation-identity
metadata; the candidate used no application workspace archive or restore.
The diagnostics ZIP has its API digest and preserved local hashes;
it is **not** a separately Sigstore-attested subject. Do not confuse those trust
levels. Signatures establish build identity and integrity, not benign source,
compiler correctness, owner approval or reproducibility.

## Tests actually completed

All **104/104 registered upstream CTest executables passed**, with zero CTest
failures, disabled tests or skipped executables; elapsed time **532.96 seconds**.
No test exclusion or local expected-failure waiver was introduced. The complete
raw diagnostic `client-build/Testing/Temporary/LastTest.log` is 128,098,807 bytes,
SHA-256 `8aabf21d511967f5d7983d923d7236d1ece5388b70accf4b4cbea9cd11d3c334`.
There is no `LastTestsFailed.log` in the retained artifact.

The raw log contains all **102 QtTest totals**: **1,623 passed, 0 failed,
18 skipped, 0 blacklisted**. Counts include initialization/cleanup and data rows.
The remaining two executables use CMocka and report **6 + 4 passing tests**.
There are **34 existing upstream XFAIL records** and no XPASS or unexpected
failure. They are reported here, not represented as successful assertions.
The receipt lists every skip/expected-failure record and its suite.

| Existing internal skips | Rows | Reason in upstream output |
| --- | --- | --- |
| ChecksumValidatorTest | 2 | `md5sum` / `sha1sum` absent |
| SyncEngineTest | 6 | bulk upload disabled by upstream test configuration |
| DownloadTest; LocalDiscoveryTest | 1 each | Windows directory permissions / open-file move semantics |
| FolderWatcherChangeDetectionTest | 2 | symlink creation privilege |
| AdvancedSettingsTest | 1 | directory permissions not enforced as required by the test |
| ActivitiesWindowQmlTest | 1 | test platform cannot transfer window activation |
| AccountWizardWindowQmlTest | 1 | layout measurement uses macOS system font |
| FolderStatusModelTest | 1 | initial upstream implementation known broken |
| SyncCfApiTest | 2 | upstream folders-on-demand expectations |

Existing XFAIL records occur in NetrcParserTest (1), ClientSideEncryptionV2Test
(3), SyncFileStatusTrackerTest (4), LocalDiscoveryTest (1), SecureFileDropTest (2),
SyncCfApiTest (22) and CfApiShellExtensionsIPCTest (1). The corresponding skip /
`QEXPECT_FAIL` code is present in the pinned official source and is outside our
changed test files. In particular, passing CTest is not proof that every Cloud
Files or E2EE scenario succeeded.

The signed JUnit report retains 100 QtTest totals; **SyncEngineTest and
DatabaseErrorTest output still exceed its 10 MiB cap**. The independently
preserved complete diagnostic raw log supplies both missing totals (61 pass /
6 skip, and 3 pass respectively). All 100 available JUnit totals match the raw
log. The signed JUnit still records the successful result of all 104 executables.
The output-cap limitation remains explicit; no implementation change or rebuild
was made during this freeze.

ClientSideEncryptionTest reports **57 passed, zero failed/skipped/blacklisted**:
13 original rows plus all 44 deterministic legacy-parser regression rows. The
targeted probe's additional synthetic diagnostic slot is not part of this normal
suite. Before/after evidence, patch rationale and the unsubmitted upstream draft
are indexed in [legacy-parser-remediation.md](legacy-parser-remediation.md).
All **75 portable regression tests** also passed locally during this handoff.

## MSI and runtime verification

The hosted verifier passed architecture, ordinary/delay import availability,
application/Qt/MSI version agreement, cabinet integrity, default Program Files
installation, explicit migration policy, isolated offscreen startup, log-backed
startup evidence, graceful IPC quit and uninstallation. Extraction, install and
uninstall returned success. Runtime verification hid the dependency prefix and
removed build-path assistance. This is hosted evidence, not execution on this
Linux review host or a physical Snapdragon laptop.

Independent read-only Linux MSI inspection matched **all 1,653 File-table rows**
by size and SHA-256 to the runtime inventory. All **122 payload PE images** and
**three embedded custom-action images** are AA64 with ASLR, high-entropy ASLR,
DEP and CFG wherever executable code makes CFG applicable. Explorer's three
shell DLLs and the embedded MSI helper pass. No test/Designer/QML-debug DLL from
the excluded development list is shipped. Deliberate runtime inclusions such as
OpenSSL's legacy provider, offscreen smoke backend and Microsoft shader support
remain documented and attributed.

The MSI template is `Arm64;1033`, minimum installer version 500, per-machine
`ALLUSERS=1`, ProductVersion `35.0.5.0`, Qt DLL version `6.11.3.0`. ProductCode is
`{E23CD3E7-FA40-4897-A734-26E0E9885D50}`; unofficial UpgradeCode is
`{F8329966-FE03-578F-8D96-740A78CDAEBC}`; Manufacturer is
`wicksense (unofficial ARM64)`. The package is **unsigned**; no self-signed
certificate or private key is supplied or trusted. Auto-update is compiled out
and `SKIPAUTOUPDATE=1`; updates require a separately reviewed ARM64 build.

All 33 raw Qt Base and 33 merged Qt catalogs pass container/coverage checks;
the raw Base bytes match the existing attested `qttranslations` package. No
Qt/dependency recompilation was needed. The separate VBScript deprecation
warning remains in [the packaging review](packaging-47608512457.md). It did not
prevent this runner's MSI install/uninstall; systems without that optional engine
still need device validation. No engine is installed or enabled automatically.

## SBOM, corresponding source, licensing and provenance

The combined CycloneDX **1.6** SBOM validates against the pinned offline schema
in both native CI/PowerShell and independent local Python `jsonschema`; local
PowerShell verification of the preserved document passed too. It contains
**2,057 components**, including every payload file and embedded installer PE.
The bundle also retains 39 vcpkg supplier SBOMs and ten original Qt
embedded-component SPDX documents. All 1,656 file-component hashes match the
payload/embedded-image audits; component identifiers are unique and all 46
dependency records reference defined components.
Every deployed PE has an input owner and exact hash. Fifty data/notice entries
have no supplier owner; they remain individually inventoried/hashed and are not
unowned executable code. Schema validity is not a vulnerability scan or a
licensing clearance: most combined component records omit a normalized license
expression, some supplier records use `NOASSERTION`, and some Qt embedded-component
versions are unknown. Inspect the retained original supplier records and notices.

All **6,944 regular files** in `corresponding-source.tar.gz` match its size/hash
inventory. This includes patched official client source, tracked orchestration,
original registry/Qt recipes and overlays, 79 retained vcpkg download archives,
libp11, verified WiX NuGet inputs and pinned WiX source. All 17 supplemental
supplier-source/notice resources match recorded SHA-512 or SHA-256. An independent
temporary Git index applied the bundled application diff to official `ff17eae`:
all **2,275 regular client-source files** match the reconstructed tree,
**284** byte-for-byte and **1,991** after the Windows checkout's LF→CRLF conversion.
Patched Git tree: `23bb2e4e1d59c877b057c560d205375d41edadf8`.

The archive has three relative symlinks, with no device nodes or external target
escape under Windows or POSIX path interpretation. Two macOS header links were
already dangling at official `ff17eae`; Windows records their relative targets
using backslashes, so they are also not portable POSIX links. The icon link has
its target present. No Windows build input is missing as a consequence. Inspect
these records without blindly extracting links or enabling unsafe extraction;
their raw targets are recorded in the receipt. This is not a new archive mechanism
and the frozen source ZIP was not rewritten.

The MSI includes **67 licensing/notice files**, including Nextcloud's COPYING and
LICENSES, libp11, supplier copyrights, Microsoft notices and WiX license. Review
the Qt module license alternatives, embedded-code notices and redistribution
terms before public distribution; this handoff does not certify legal compliance.
The original audit did not complete vulnerability review of every non-Qt port.
That remains a security review responsibility, not a consequence of passing the
SBOM schema. No bit-for-bit reproducibility or compiler-to-source proof is claimed.

The build reused all 39 required packages with `--only-binarycaching` and no
dependency source fallback. Six signed seals bind exact workflow/ref/commit/run,
package/output hashes, input/patch identities, triplet/compiler configuration and
compiler binary fingerprints. All six were reverified offline, including exact
run-attempt identity. Producer runs are **47542542734** (verified foundation),
**47543426472** (Qt Base), and **47561503685** (base/icons/QML/full).
These identities and the final orchestration identity are all retained; a single
cold monolithic rebuild was not required. Attestation does not establish that a
compromised supplier, runner or compiler emitted benign bytes.

## Independent-review and physical-device gates

The reviewer should start with the exact commit and hashes above, not current
main's documentation tip. Recheck each [original finding's disposition](remediation.md#findings-decisions-and-verification),
the legacy parser patch (including valid formats and authentication rejection),
Qt backports, sealed dependency lineage, installer transformations, runtime/license
inventory and the signed bundle's policy fingerprints. Preserve the review's own
source/installer digests and decision. The upstream bug report remains an
unsubmitted local draft; do not submit or publish it as part of this review.

GitHub safeguards were re-read, not changed: main requires PRs, signed commits,
the strict `portable` check and resolved conversations, with no bypass actors;
tag rulesets block `main` ambiguity and release-tag mutation/deletion. Actions
must be GitHub-owned and SHA-pinned. Required PR approval count is **zero**, a
sole-maintainer limitation, not independent human review. The release environment
requires explicit wicksense approval, permits self-review as authorized, disallows
admin bypass and accepts only main. No paid upgrade was needed for these controls
in this public repository. The account owner can still edit repository settings;
2FA/token hygiene has not been independently verified.

Use **only the 59,183,796-byte MSI with SHA-256 `ca3ca17e…fc69db8` above** for
the forthcoming device-test record. On the physical device, before execution:

```powershell
Get-FileHash .\Nextcloud-35.0.5-Unofficial-arm64.msi -Algorithm SHA256
Get-AuthenticodeSignature .\Nextcloud-35.0.5-Unofficial-arm64.msi
```

Expect the exact full hash above and an unsigned MSI, not a trusted publisher
signature. After reviewer clearance for device evaluation, follow every item in
[the physical checklist](../testing.md#physical-windows-arm64-checklist) with a
disposable account, synthetic files and an independent backup. Record tester,
device/Windows build, server version and exact installer hash, with pass/fail
evidence for authentication/credentials, TLS negative case, sync/conflicts/large
files, selective sync, VFS/Explorer, restart/reboot/network/sleep recovery and
uninstall/data preservation. Include live E2EE interoperability if used.

Test that installation **blocks the existing official x64/legacy client without
removing it**. Migration is explicit uninstall-and-switch after backup; automatic
replacement is no longer intended. Shared account settings, URL and COM identities
make side-by-side operation unsupported. Reverse installation of an official MSI
cannot be made aware of this build; uninstall ARM64 first. Same-family upgrade
and both migration directions need separate disposable-device validation.

Independent re-review, physical-device/live-server validation, an explicit owner
decision and exact-candidate approval remain open. Both approval flags are false.
No release exists, no environment deployment was requested, no build was
dispatched during this handoff, and implementation remains frozen.
