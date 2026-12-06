# Legacy encrypted-data parser correction

**2026-12-06 compatibility correction:** the earlier native results below apply
to the previous patch revision, which incorrectly restricted private IVs to 12
bytes. [N-02 validation](n01-n02-remediation.md#n-02-authentic-historical-writers-and-parser-behavior)
authenticates iOS's 16-byte format and updates patch 0005. The current patch has
53 added regression rows; its targeted native run is still pending. This update
supersedes the older compatibility scope and at-most-four-candidates statements.


## Scope, provenance and upstream check

The owner explicitly authorized this application correction after native diagnostic
[47585356609](https://github.com/wicksense/nextcloud-desktop-arm64/actions/runs/47585356609)
reproduced the deterministic IV suffix collision with Qt 6.11.3 and CFG enabled.
Its artifact `15960902941` was downloaded and verified against outer SHA-256
`ddc71f6f9fddea27f6f0b9f52d865a48c33e4e2198c67672f8558ca48950182d`.
The modern assertion passed, the legacy assertion failed, and all 13 original
QtTest rows passed. The original candidate failure is analysed
[separately](test-failure-47580906765.md); its random input was not captured.

The independently authored [patch](../../patches/nextcloud/0005-legacy-cipher-boundaries.patch)
is based on official v35.0.5 commit `ff17eae15133515d7bf9031f47cc6be271b140ca`.
It touches only `src/libsync/clientsideencryption.cpp` and its existing
`test/testclientsideencryption.cpp`. Original licensing/attribution is retained
(GPL-2.0-or-later implementation and CC0-1.0 tests). No unofficial port code or
binary is used. The manifest pins its SHA-256 and applies it independently after
the existing four application patches.

Before implementation, official master at
[`6d11987018ebb8e5e928436436fbd80813048886`](https://github.com/nextcloud/desktop/tree/6d11987018ebb8e5e928436436fbd80813048886)
still contained the same unbounded legacy splitter. Two pages of file history
(200 commits), relevant public issue/PR searches and the historical format changes
were inspected. No existing relevant repair was found; this is not a claim that
all unpublished or unindexed work was searched. The proposed patch passes strict
`git apply --check --whitespace=error-all` against that inspected head too.

Historical evidence:

- [`4ef42e53d33062d593aa8264264676796f7170ea`](https://github.com/nextcloud/desktop/commit/4ef42e53d33062d593aa8264264676796f7170ea)
  changed writers from `fA==` to `|`. Its source confirms 12-byte private-key IVs
  and 16-byte symmetric IVs, unchanged in the pinned release.
- [`ef3c516598e35a4e7e7986fb7826e9dabfe6e837`](https://github.com/nextcloud/desktop/commit/ef3c516598e35a4e7e7986fb7826e9dabfe6e837)
  added the legacy splitter and original old-storage tests.
- [`d5339265fb08d820c6c18fb6835c765c3e4f57c2`](https://github.com/nextcloud/desktop/commit/d5339265fb08d820c6c18fb6835c765c3e4f57c2)
  changed private-key callers from salt-stripped two-field input to full three-field
  input; both are preserved.
- [`595eb78c8a2a6c43f4112f976de062ede64d52ab`](https://github.com/nextcloud/desktop/commit/595eb78c8a2a6c43f4112f976de062ede64d52ab)
  introduced separate salt extraction, which must share the same interpretation.

## Callers and accepted layouts

`oldCipherFormatSplit` has one direct caller, `splitCipherParts`. Its three callers
are all updated with explicit format hints:

| Caller | Legacy fields | Legacy IV | Use |
| --- | --- | --- | --- |
| `decryptStringSymmetric` | ciphertext+tag, IV | 12 or 16 bytes | `FolderMetadata::decryptJsonObject`, legacy encrypted metadata |
| `decryptPrivateKey` | ciphertext+tag, IV, optional salt | 12 or 16 bytes | User private-key recovery; PBKDF-generated keys and historical derivations |
| `extractPrivateKeySalt` | Same private-key parser; requires third field to return salt | 12 or 16 bytes | Recover salt before the existing password derivations |

Current writers use a 40-byte salt, but the helper accepts caller-supplied salt;
tests also cover three-byte and empty salts. Salt-stripped private keys remain
accepted. Padded Base64 and equivalent wholly unpadded fields are accepted.
Modern `|` records retain support for nonempty IV lengths beyond those used by the
legacy writers. No real user ciphertext has been collected or tested; compatibility
claims concern the documented writer layouts and tested synthetic fixtures.

## Exact implementation change and security reasoning

The new validator checks field count, canonical Base64 with optional omitted
padding, a complete authentication tag in the ciphertext field, and the expected
legacy IV byte count. Modern data has unambiguous separators and retains existing
nonempty IV-length support. Invalid characters, whitespace, partial/misplaced
padding, nonzero pad bits, missing fields and extra fields are rejected.

A Base64 field can contain `fA==` only as its final quartet. The first occurrence
is therefore either a true separator or a ciphertext suffix immediately followed
by the separator. Only those two positions are considered. Each position has at
most two possible IV widths (padded or unpadded). Salt is the whole remaining
field; its own `fA==` suffix is never split. Parsing accepts exactly one valid
interpretation; zero or multiple interpretations return empty before decryption.
There is no recursive/unbounded partition search and no authentication retry.
Work is linear in input length with at most four structural candidates.

Minimum decryption-key lengths are checked before calling EVP: 16 bytes for
symmetric and 32 for private-key AES. Longer key buffers remain accepted with the
same EVP prefix semantics as before. Six original test keys (`foo`) are replaced
with correctly sized public synthetic keys, preserving every original case and
assertion while eliminating their out-of-bounds reads.

A local source comparison confirms every cryptographic algorithm, password
function, IV generation function and GCM authentication operation is byte-for-byte
unchanged. The only production changes are the splitter/validator, three format
arguments, and two minimum-length guards. No IV, ciphertext, tag or plaintext is
rewritten by the parser. Wrong keys and tampering still fail authentication.
Salt extraction establishes structure only, not authenticity: salt was not GCM
AAD before this patch and that cryptographic format is not changed.

## Regression coverage and actual validation

The existing ClientSideEncryptionTest gains 26 deterministic valid-format rows
and 18 malformed-format rows. The valid rows additionally check incorrect keys,
empty/undersized keys, altered ciphertext, altered tag bytes and altered IVs.
They cover IV-only and simultaneous ciphertext/IV collisions, private ciphertext
and salt suffix collisions, salt-stripped keys, empty/short/40-byte salt, padded
and unpadded fields, and modern alternate IV lengths. These represent 279 new
assertions. Original 13 QtTest rows remain; the explicitly selected diagnostic
also retains its independent fixed-vector assertion, for 58 rows in the targeted
run (57 in the ordinary suite, which does not inject that diagnostic slot).

Completed locally:

- Independent format/AES-GCM model: **11,446 checks passed**, including 1,000
  deterministic randomized valid records, plaintext lengths 0–64, fixed collision
  vectors and malformed/authentication rejection. It uses already-installed
  cryptography 46.0.5/OpenSSL 3.5.5 on Linux. It is not execution of the C++ client.
- GCC C++17 syntax/type checking passed for the exact parser and added QtTest
  methods using the already-preserved official Qt 6.11.2 headers. No application
  binary was linked or run locally; the selected native runtime remains 6.11.3.
- All **69 portable repository tests passed**. The patch-boundary test permits
  only this named patch's two reviewed files; other core modifications remain
  forbidden by that policy.
- Actual PowerShell production patch application passed against a clean pinned
  source tree: nine hashes checked, all five application patches applied strictly,
  final whitespace check passed, resulting two files match reviewed bytes.
- PowerShell syntax, MSI helper compilation, phase/feature checks, all nine actual
  patch paths/hashes, 14 unsafe-path rejections and all wrong-hash cases passed.
  Actionlint and repository diff checks passed.
- The source comparison confirms every original test/assertion remains (only
  six key fixtures differ), and cryptographic code outside the stated changes
  remains byte-identical. Dependency namespace stays
  `102b94f44d3aa4dbbd1d06fd`; all 39 packages/attestations and dependency patch
  files remain unchanged. No dependency source fallback or rebuild is requested.

Native corrected-parser execution passed in
[47590929441](https://github.com/wicksense/nextcloud-desktop-arm64/actions/runs/47590929441),
at source `7e65862e552dc53ef73386ffbeb3d0daec8a6580`, using Qt 6.11.3/MSVC on
native Windows ARM64. The complete verbose log has 58 distinct PASS rows and
402 logged assertions: all 13 original rows, all 44 additional regression rows,
and the independent fixed-vector probe. Totals are **58 passed, 0 failed,
0 skipped, 0 blacklisted**; process exit is 0, with no expected-failure outcome.
Original row names match the before-patch log. The exact instrumented source
matches the reviewed test file plus only the existing diagnostic fixture.
The artifact ZIP's SHA-256 matches GitHub's digest. Before/after artifacts and
complete logs are preserved locally and indexed in the
[preservation register](baseline-preservation.json); they are diagnostic proof,
not a final installer attestation. The cache-only consumer retained all 39 verified
packages and all six signature verification records. No dependency rebuild occurred.

The complete candidate can now proceed through the existing unchanged All phase
and separate final attestation job. Full CTest, MSI, combined SBOM/source/provenance,
independent security re-review, live E2EE migration and physical-device testing
are still required. No workspace checkpoint or architecture change is introduced;
no release is approved.

## Upstream review material

An untracked local bug-report draft is prepared for the owner, following the
upstream form's fields and linking this standalone patch. It explicitly records
that no live Nextcloud instance was exercised and records the inspected corrected
native result. Nothing has been submitted to Nextcloud, including issues, PRs,
comments or security reports. The owner must review, rewrite submission text in
their own words where required, verify the change and decide the reporting route.
The AI disclosure and human-only DCO certification requirements are retained;
no Signed-off-by certification is generated by the agent.
