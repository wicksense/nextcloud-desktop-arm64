# Independent audit remediation

The complete [audit of 9a5dad7](independent-audit-9a5dad7.md) was read and checked
against the implementation, original checkpoint contents, GitHub job metadata and
Qt's current advisories on 2026-12-05. This is a working evidence register, not
production approval. No installer publication is authorized.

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
| F-06 Qt | Valid and incomplete: newer advisories exist. Move to 6.11.3 plus official post-release backports, retaining the HSTS fix; preserve non-Qt registry pins. | All selected patches applied to checksum-verified official 6.11.3 module source locally. Native compilation, full tests and installed runtime version still required. See security update analysis below. |
| F-07 tag called main | Valid latent bypass. Compare full refs; signed seals require refs/heads/main and exact source commit, and producer commits must be ancestors of main. | Regression covers refs/tags/main. Tag creation restriction and protected branch still required. |
| F-08 attestations vs approval | Valid documentation/consumer ambiguity. Attestation is build identity, never owner approval. Candidate status and source lock must be checked separately; publication stays disabled. | Strict signer workflow/full-ref/exact-source verification required. A successful candidate is not an approved release. |
| F-09 payload | Valid overbroad copying; static imports alone do not establish absence of dynamic use. Replace blanket DLL copying with deployment/import closure and explicit dynamic runtime components. | Keep upstream functionality, including TLS/PKCS#11, QML, translations and shader support. Record deliberate inclusions; validate installed startup and imports after trimming. |
| F-10 CFG | Valid hardening gap. Add /guard:cf to dependency triplet, libp11 and application/shell compiler/link flags. | Native PE mitigation audit must demonstrate the result; supplier custom actions require separate policy because their binaries cannot be changed by local compiler flags. No blanket Microsoft-name exemption. |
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
changing 6.11.2 to 6.11.3 is insufficient. Qt publishes official 6.11 backports
for later issues; these are retained verbatim, with source URL, archive/member
provenance and SHA-256 in the patch register. The HSTS erase/use correction still
applies to the official 6.11.3 source.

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
  and official Qt5Compat XML/codec backports after the release are included.
- [CVE-2026-105939 advisory](https://www.qt.io/blog/security-advisory-cve-2026-105939-qt)
  says 6.11.3 is fixed, but its published backport still applies to the official
  6.11.3 tarball. Retain that exact fix rather than relying on version wording.
- [Brotli CVE-2026-111497](https://www.qt.io/blog/security-advisory-cve-2026-111497-qt)
  requires Brotli >=1.2.1; the locked system Brotli is already 1.2.1. This is a
  security-relevant reason to keep the coherent source dependency set.

Qt 6.12.1 is newer, but changing series and recipes would broaden compatibility
work without eliminating the need to triage current advisories. CVE-2026-15037
(XML comment/CDATA/PI serialization) is reported fixed only in 6.12.0 in the wiki;
its applicability and any official 6.11 backport require explicit review before
production approval. No claim that all dependencies have no vulnerabilities is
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
