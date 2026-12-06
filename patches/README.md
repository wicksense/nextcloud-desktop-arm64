# Patch register

The application comes from the official commit in [versions.json](../config/versions.json).
[manifest.json](manifest.json) fixes patch order, target and SHA-256. Every patch
is mandatory; failed context or an upstream-integrated patch requires a maintainer
to review/remove it. The automation never regenerates or weakens patches.

| Patch | Purpose and provenance | Security / removal condition |
| --- | --- | --- |
| [Windows installer target](nextcloud/0001-windows-arm64-installer-target.patch) | Independently expressed build-only adaptation informed by krotkeN commit `4935933af4758e94ff79994729aecf932b57ee95`, official base `a7e0262fafeb26225f2e8f74dfe0a4f21486db3b`. Detect the compiler target, set MSI architecture, choose ARM64 SDK libraries and 64-bit WiX branches. | No registry operations, authentication or sync logic added. Remove once official CMake/WiX handles ARM64 with the selected SDK. Based on upstream GPL-2.0-or-later files. |
| [CfApi SDK host tools](nextcloud/0002-cfapi-sdk-host-tools.patch) | Host-tool lookup informed by the same port and verified against official 35.0.5. Prefer ARM64 SDK tools on an ARM64 host; x64/x86 host-tool fallback is explicit. | Does not change CfApi runtime code. Compile fails if no suitable tool exists. Remove when upstream selects host tools correctly. Based on upstream GPL-2.0-or-later files. |
| [Static installer helper runtime](nextcloud/0003-static-installer-helper-runtime.patch) | Independently authored from official 35.0.5's existing static-CRT intent. Modern CMake's CMP0091 selects the runtime through `MSVC_RUNTIME_LIBRARY`; replacing `/MD` in flag strings does not set that property. | Keeps only the Windows helper subtree static, so installer custom actions can load before app-local CRT files are installed. MSI import verification rejects redistributable dependencies even if CI already has them. Remove when upstream sets the property. No application behavior change. |
| [UTC date boundaries](nextcloud/0004-date-boundaries-utc.patch) | Two conversions taken from reviewed krotkeN commit `4935933af4758e94ff79994729aecf932b57ee95`, independently reproduced on official 35.0.5 in diagnostic run 47443332321. | A deliberate, narrow application behavior fix: interpret boundary epoch milliseconds in UTC, matching the getters and ordinary date setter. No networking, auth or sync changes. Original upstream tests remain intact. Remove when upstream integrates the correction. Based on upstream GPL-2.0-or-later source. |
| [Legacy cipher boundaries](nextcloud/0005-legacy-cipher-boundaries.patch) | Independently authored against official 35.0.5 after native fixed-vector reproduction in 47585356609. Recognized 12/16-byte legacy IVs, including authentic historical iOS private keys; strict Base64 and bounded candidate parsing preserve ciphertext/IV/salt suffixes and salt-stripped private keys. Adds deterministic tests and safe minimum decryption-key lengths; retains every original test/assertion with valid synthetic keys. | Application parsing change explicitly authorized by the owner. No algorithm, derivation, IV generation or GCM authentication change. See [review and validation](../docs/audit/legacy-parser-remediation.md). Previous patch revision native run [47590929441](https://github.com/wicksense/nextcloud-desktop-arm64/actions/runs/47590929441) passed all 58 rows with no failures or skips; it predates the N-02 compatibility correction. Current local validation passes; targeted native and full replacement candidate validation remain required. Remove after equivalent upstream integration; no upstream submission has been made. GPL-2.0-or-later source / CC0-1.0 tests retain upstream attribution. |
| [Qt HSTS](dependencies/0001-qtbase-hsts-expired-policy.patch) | Verbatim Nextcloud Qt patch from `nextcloud/craft-blueprints-kde` commit `0a90cd063b15a90d52b20108f5f22cd2b7841cd6`, path `libs/qt6/qtbase/qtbase-hsts-expired-policy.diff`. Moves erase after the observed policy is used. | Preserves an upstream dependency security fix for expired HSTS policy handling; no TLS checks disabled. Applies to Qt 6.11.2 source via the exported Qt recipe. Retain Qt's original source licensing (LGPL/GPL choices), not this repository's helper-script license. Remove only after confirming the fix is in the new Qt source. |

The Qt recipe is exported from vcpkg tree
`afa1f0a738df218e1e206f7de5dce8f2296a68a9`, commit
`b08975f4fdf01ad9a5c08db8f1953a57d11e8b26`. Its source SHA-512 was verified
against the downloaded official Qt archive. The recipe's own upstream patches
remain intact; the HSTS patch is appended. Nextcloud's macOS style and path patches
are irrelevant to this Windows target. Its QTEST_MAX_WARNINGS adjustment and SBOM
staging patch are not silently claimed present: vcpkg supplies a different recipe
and its supplier SBOMs. Reassess those differences on any Qt test/build failure.

To reproduce comparison evidence, clone each reference repository without running
its scripts, fetch official history, then run `git merge-base` and
`git diff <officialBase> <head>` using [source-evidence.json](../docs/source-evidence.json).
Keep diffs and review notes when refreshing a patch. No unofficial source repository
is fetched by the build pipeline.

## Qt 6.11.3 security update

The applied dependency set is the existing Nextcloud HSTS correction, the two
Qt-published CVE-2026-116337 HTTP response size-limit patches, and the Qt-published
CVE-2026-123706 VectorImage buffer-size correction. These retain upstream author
and licence headers and are pinned in the manifest. Their public Qt source URLs
and hashes are recorded in the security config.

Twenty other downloaded backports are already incorporated into the selected
release. The official Qt5Compat/WebSockets fix commits were verified as ancestors
of v6.11.3; the SSPI fix was verified directly in the release source. They are
recorded as included fixes and are not reapplied. See the audit remediation and
strict Windows-recipe patch preflight records. No patch failure is waived.
