# N-01 / N-02 remediation and validation handoff

2026-12-06. The complete [independent re-review](independent-rereview-58ad69c.md)
was read and both blockers independently reproduced. **No production approval.**
Candidate [47613580097](final-candidate-47613580097.md) is superseded as the proposed
production candidate, but its original MSI, complete signed bundle, diagnostics,
attestation and receipt are preserved unchanged. The earlier Qt 6.11.2 installer
and compiled comparison checkpoint are also retained. No release was published.

## Finding disposition

| Finding | Independent assessment / implemented correction | Evidence / remaining gate |
| --- | --- | --- |
| N-01 | Confirmed. Five command-line cache assignments replaced CMake defaults. Use the corresponding `*_FLAGS_INIT` fragments so CMake appends platform defaults and CFG remains enabled. | Complete cache comparison and native binary counts below. Native unwinding/CFG probe passed in 47659284577; RC verifier correction and baseline graph replay pass locally; application image validation remains pending. |
| N-02 | Confirmed. Historical official iOS private keys used 16-byte IVs; old patch 0005 rejected them. Recognize canonical legacy 12/16-byte IVs before one authenticated decryption. | Authentic source, fixed vectors, before/after model and native test additions below. All 67 native diagnostic rows passed in 47667251704; complete candidate and independent/device validation remain pending. |
| Sigstore trust-root limitation | Resolved for this verification environment using supported official tooling. No custom verifier was introduced. | GitHub CLI 2.106.1 verified both TUF repositories, the final bundle and all six dependency statements. Commands below. |
| N-03 | Existing low-severity producer trust-boundary hardening remains open; no current-candidate substitution demonstrated. | Six statements reverified with pinned producer commits/workflows. Existing producer/run/attempt/digest/ABI checks remain mandatory. This turn does not change dependency trust architecture. |
| N-04 | Accepted factual correction: two checksum-test skips result from the repository's PATH filtering, not solely upstream platform guards. | Of 18 historical skips, md5sum/sha1sum absence accounts for two. No test is disabled or skip waiver added. |
| N-05 | Added the translation deployer and the new compiler verification inputs to the existing promotion policy list. | Old bundles cannot be promoted under a changed verifier. Exact candidate approval and protected environment are retained. |
| Runtime advisories | New liblzma 5.8.4 advisories and HarfBuzz maintenance fixes require explicit follow-up assessment. | [Runtime review](runtime-advisories-20261206.md). Dependency versions have not been changed or rebuilt. |
| F-02 / F-11 | Still open. | Independent re-review of the replacement installer and physical-device/live-account testing must use its new digest. |
| Distribution-only work | Deferred as requested. | Licence clearance, trademark review, immutable releases and public source hosting do not imply permission to publish. |

## N-01: evidence and narrow build correction

The baseline cache comes from preserved compiled run 47447450596, repackaged in
47455807293. Comparing **all 35 compiler/resource/linker flag cache entries** with
47613580097 found exactly five changed entries:

| Setting | Original successful baseline | Superseded candidate |
| --- | --- | --- |
| `CMAKE_C_FLAGS` | `/DWIN32 /D_WINDOWS` | `/guard:cf` |
| `CMAKE_CXX_FLAGS` | `/DWIN32 /D_WINDOWS /GR /EHsc` | `/guard:cf` |
| `CMAKE_EXE_LINKER_FLAGS` | `/machine:ARM64` | `/guard:cf` |
| `CMAKE_SHARED_LINKER_FLAGS` | `/machine:ARM64` | `/guard:cf` |
| `CMAKE_MODULE_LINKER_FLAGS` | `/machine:ARM64` | `/guard:cf` |

Release/debug optimization flags, RC flags, static-library flags and stack reserve
were unchanged. Absence of explicit `/GR` alone does **not** establish disabled
RTTI: MSVC normally enables it. The native MSI helper also already appends its own
upstream `/EHsc`; the finding's global flag loss does not mean every helper lacked
unwinding. These qualifications do not reduce the demonstrated application defect.
Microsoft documents the missing destructor unwinding without
[/EHsc](https://learn.microsoft.com/en-us/cpp/build/reference/eh-exception-handling-model).
[CMake's INIT variables](https://cmake.org/cmake/help/latest/variable/CMAKE_LANG_FLAGS_INIT.html)
and [its pinned Windows-MSVC module](https://github.com/Kitware/CMake/blob/v4.5.1/Modules/Platform/Windows-MSVC.cmake)
show how defaults extend the supplied fragments. No hand-maintained substitute
set of CMake defaults is injected.

Independent parsing of both real MSI cabinets exactly reproduced the reviewer's
ARM64 records resolving to imported `__CxxFrameHandler3`:

| Image | Baseline | Superseded candidate |
| --- | ---: | ---: |
| nextcloudsync.dll | 1650 | 44 |
| nextcloud.exe | 2402 | 9 |
| nextcloud_csync.dll | 338 | 27 |
| CfApiShellExtensions.dll | 92 | 60 |
| NCOverlays.dll | 21 | 7 |
| NCContextMenu.dll | 8 | 5 |
| Qt6Core.dll (dependency control) | 3328 | 3332 |

The extended existing [PE audit](../../scripts/pe_audit.py) was tested against all
122 actual candidate images, including bounded ARM64 unwind/import-thunk and CFG
load-configuration inspection. Static-CRT helpers have internal exception handlers,
so they are checked through language-handler metadata and their effective compiler
options rather than an imported `__CxxFrameHandler3` count.

[Compiler verification](../../scripts/compiler_configuration.py) checks every
exported C/C++ compilation command, complete baseline option sets for nine main,
shell and helper targets, all baseline cache flag families, static MSI-helper CRT,
and CFG/native architecture on generated link commands. Full effective commands
and historical comparisons are retained in JSON. Generated baseline Ninja flags
were recovered directly from the preserved checkpoint; tests distinguish those
captured flags from reconstructed command fixtures. A new tiny EXE/SHARED/MODULE
[test fixture](../../tools/compiler-probe/) verifies destructor unwinding outside
`try` blocks, across a DLL boundary and in a dynamically loaded module. It also
exercises actual indirect calls, audits ARM64 C++ exception/CFG metadata, and
retains diagnostic binaries. These checks run before application compilation and
remain mandatory in the existing candidate All path. No dependency flags changed.

## N-02: authentic historical writers and parser behavior

Official iOS commit
[`ac004359470cd0339e1e3c884661208258c53c22`](https://github.com/nextcloud/ios/blob/ac004359470cd0339e1e3c884661208258c53c22/iOSClient/Security/NCEndToEndEncryption.m)
(2018-06-26) defines `AES_IVEC_LENGTH=16`, `AES_SALT_LENGTH=40`,
`PBKDF2_INTERACTION_COUNT=1024`, SHA1 derivation and `fA==` separation. Its writer
serializes `base64(ciphertext || 16-byte tag) fA== base64(IV) fA== base64(salt)`.
The authentic file's Git blob is `5abfa104b200502ee8980d83f647bf3d27c6062c`;
SHA-256 is `6075b3b0578f5156baf81b603b5c5a56306beb640fe6b4ee109b0b5f10552b37`.
The API response was re-retrieved and both identities checked against preserved
bytes. Four 2017 source samples and the later 2020/2023 `|` writers are retained.
Official Android stable-3.3.0 also uses the legacy separator, 16-byte symmetric
IVs and provider-generated private-key IVs; its source does not establish the
provider's actual historical IV length, and no such measurement is claimed.

All three consumers were inspected: metadata decryption, private-key decryption,
and salt extraction before the existing current/SHA1/old SHA1 key derivations.
Both private-key consumers now use the same recognized IV set. The symmetric
parser also retains upstream's authenticated 12-byte alternate-IV compatibility;
its writer remains 16 bytes. Modern `|` inputs preserve nonempty variable IV
lengths. Full and salt-stripped private keys and padded/unpadded encodings remain
supported. At most six canonical structural candidates are considered; zero or
multiple interpretations fail before decryption. No key/IV guessing or repeated
GCM decryption is used. All EVP operations, nonce generation and KDF implementations
are byte-identical to pinned upstream after removing the previously approved key
length guards and parser-call arguments from the comparison.

Current official desktop master
[`76a95f68ba501060645dbf22ac5e57cb2d632446`](https://github.com/nextcloud/desktop/blob/76a95f68ba501060645dbf22ac5e57cb2d632446/src/libsync/clientsideencryption.cpp)
still has the original delimiter splitter. The upstream issue remains a local,
unsubmitted draft; the 16-byte rejection is our earlier patch's regression, not
an accusation that upstream rejects the iOS format.

Eight fixed public AES-GCM vectors cover 12/16-byte private IVs and all three
existing derivations. Six collide in ciphertext/tag, IV where possible and salt;
two are non-colliding historical examples. The 16-byte SHA1/1024 example decrypts
with original upstream, is rejected by prior 0005, and succeeds after correction.
Native additions exercise 64 layout combinations, wrong passphrases/salts,
every ciphertext/tag byte, every IV byte and truncated authentication fields.
All original tests remain. One earlier malformed-row IV becomes 15 bytes because
16-byte-IV plus salt is now correctly a valid private-key layout; that row still
must fail both consumers. A symmetric legacy alternate-IV row is added too.

## Local validation and next native gate

- **88/88 portable tests pass**, including actual baseline Ninja/cache fixtures,
  per-source override rejection, ARM64 exception/CFG malformed fixtures and the
  historical parser vectors.
- **15,350 independent local parser/real AEAD checks pass**, including all 64 new
  historical combinations. This is Python format modeling plus cryptography's
  AESGCM, **not** execution of native Nextcloud/Qt.
- Actual PowerShell application of every manifest patch passes on a fresh Git
  checkout of pinned `ff17eae`; resulting application/test SHA-256 values are
  `fa7ea63b8438e3327f456cacd4ac5556fc6542f050f6a5e1b5b7770a5b933dda` and
  `f67544beb60ba71d558cfeddcaf95fdab4dea6c89725b2864e755de66afaef50`.
- PowerShell syntax, real INIT-argument extraction, existing environment,
  patch-path/hash and translation regression fixtures pass; actionlint passes.
- Dependency namespace remains **102b94f44d3aa4dbbd1d06fd**. All dependency pins,
  triplet, compiler identity checks, producer locks and dependency patch bytes
  remain unchanged. Restore all **39** verified packages with no source fallback.

Run **47659284577** restored all 39 packages, passed native unwinding and all
three probe PE checks, then failed at the verifier's missing RC classification
before application compilation/encryption. [The RC correction receipt](rc-verifier-47659284577.json)
records diagnostic artifact 15992226310, its verified digest, complete baseline
replay (593 C++ / 3 C / 14 RC, 117 links), 94 passing portable tests and local
reverification of the probe binaries. The failed-run database/Ninja commands were
not retained, so exact replay of those inputs is unavailable. They will now enter
the existing diagnostic/evidence collection before validation. RC identity is
bound to the configured SDK path and the existing toolchain RC SHA-256; RC does
not receive C/C++ flags or satisfy C/C++ target coverage.

Complete retry **47663461284** passed the generated compiler checks but failed
compiling two calls to historical derivation functions that are absent from the
public header and not exported by the sync DLL. The current helper is not exported
either. The narrow test-only correction uses public OpenSSL PBKDF2 with upstream's
SHA256/600000, SHA1/600000 and SHA1/1024 parameter sets and 32-byte results. It
checks derivation success and all three output sizes. No production interface,
cryptographic implementation, test row or existing assertion changed. See the
[correction receipt](kdf-test-linkage-47663461284.json) for pinned source and hashes.
All 94 portable tests and PowerShell/patch checks pass; local Linux C++/OpenSSL
compile/link/run matches 24 fixture keys against independent hashlib. The actual
failed-run database (610 commands / 117 links) now replays successfully as well.

[Targeted run 47667251704](https://github.com/wicksense/nextcloud-desktop-arm64/actions/runs/47667251704)
compiled, linked and executed the corrected test successfully: **67 passed,
0 failed / skipped / blacklisted**, zero expected failures, exit 0 (1,544 ms).
All 13 original rows, 53 regressions and one synthetic diagnostic were confirmed
against the complete QtTest log. Artifact **15995622028**, SHA-256
`d67fe95543da3f860b8b8270f30d73ff3507fb54a1b7d3c8e5108d9b88193ed3`,
and the full job log are preserved. [The receipt](encryption-native-47667251704.json)
records all row names and evidence hashes. All 39 packages and 79 source archives
restored; six unchanged seals, generated compiler/linker/resource policy, native
unwinding and probe/helper PE metadata checks passed.

The targeted gate is satisfied. Next is the existing complete All candidate,
including 66 encryption rows (the diagnostic-only synthetic slot is absent),
all 104 upstream suites, MSI install/startup/uninstall verification, complete
SBOM/source/licensing bundle, checksums/provenance and separate final attestation.
No workspace checkpoint is created. The replacement MSI does not exist yet;
independent review and physical-device testing remain required.

## Supported trust-root verification

Official GitHub CLI **2.106.1** successfully refreshed and verified both public
Sigstore and GitHub TUF repositories. It then verified the preserved final ZIP
and all six dependency seals, each pinned to its exact producer commit and signer
workflow, with GitHub-hosted runner and full main ref enforcement. No manually
trusted CDN root or custom cryptographic implementation was used. The CLI and its
own embedded bootstrap roots remain a software-distribution trust assumption.

```sh
gh attestation trusted-root --verify-only
gh attestation verify verified-build.zip \
  --repo wicksense/nextcloud-desktop-arm64 \
  --signer-workflow wicksense/nextcloud-desktop-arm64/.github/workflows/build-arm64.yml \
  --source-ref refs/heads/main \
  --source-digest 58ad69c7e4fdbf6aca0075c1b596b1135c36c3f8 \
  --deny-self-hosted-runners --predicate-type https://slsa.dev/provenance/v1 \
  --format json
gh attestation trusted-root > verified-trusted-root.jsonl
```

For each dependency statement, use `gh attestation verify statement.json --bundle
provenance.sigstore.json` with that producer's exact `--source-digest`, signer
workflow and the same ref/runner restrictions. The [official command manual](https://cli.github.com/manual/gh_attestation_trusted-root)
explains online and offline root handling. Saved offline roots are authenticated
by this successful supported refresh; do not substitute an arbitrary downloaded
root as proof of trust. Detailed verification JSON, TUF logs, actual MSI extracts,
comparison data and local test logs are retained locally under
[the remediation evidence directory](../../.work/n01-n02/).
