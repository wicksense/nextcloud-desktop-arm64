# Maintenance and release operations

## Initial repository configuration

Publishing a repository is a separate human-approved action. Once hosted, enable
Actions and native Windows ARM64 runner entitlement. Configure branch protection
for the approved default branch, require reviews/checks, restrict workflow/lock/
patch modifications, and allow Actions to create draft pull requests if maintenance
PRs are desired. Protect the `release` environment with required reviewers and
disabled administrator bypass and limit it to the default branch. For this sole
maintainer, Prevent self-review is disabled by explicit owner request; the owner
must still manually approve every publication job. This is owner approval, not
independent human review. Public trusted builds
automatically request GitHub artifact attestations. For private repositories, set
`ENABLE_ATTESTATIONS=true` only when the plan supports them.
The publication script refuses an environment without those review protections.
Do not add signing keys to this repository. No secrets are needed for builds.

## Daily discovery

[check-upstream.yml](../.github/workflows/check-upstream.yml) runs at 09:23 UTC
daily (03:23 CST / 04:23 CDT). GitHub may delay schedules or disable them in inactive
repositories. Discovery considers official non-draft, non-prerelease `vX.Y.Z`
releases, resolves the official tag, and checks official GitHub/download assets,
installer/workflow source markers and issue 1677. Source strings/issue closure
are advisory; a maintainer must establish official ARM64 support and feature parity.

For a new version it builds official source using the current approved dependency
pins and patch stack, then opens a **draft** PR changing only
`config/candidate.json`. Build success/failure and diagnostic links are reported.
It does not edit `config/versions.json`. Existing PRs (including closed candidates)
prevent repeat daily builds for that tag. There is no automatic force-push,
AI patch repair, test skipping, release replacement or publication. Re-run failed
candidates manually after investigating. Only the separate trusted dependency producer
can populate accepted per-package caches; see [build performance](build-performance.md).

The PR writer is a separate fixed-code job with write permissions. Compilation
has read-only permissions. GitHub's default token does not trigger ordinary PR
workflows for bot-created PRs; the reusable candidate build already ran in the
maintenance workflow. Publication accepts only a successful manual native build;
the daily bot build is not itself publication approval.

## Promoting a candidate

1. Review release/security notes, the exact commit and ARM64 support evidence.
2. Read the old/new official Windows source, Craft configuration and dependency
   patch sets. Check whether the dependency closure needs updating. A new release
   is initially attempted with old dependency pins; build success does not prove
   that upstream's changed requirements were respected.
3. Replay existing patches on a clean checkout. If upstream includes a patch,
   remove it with an explicit review and update its manifest. Never silently
   skip failed/reversed patches or enable fuzzy repair. Keep one purpose per patch.
4. Change approved upstream tag, semantic version and resolved commit together
   in `config/versions.json`, and update the dependency manifest's project version.
   Refresh dependency pins only as part of a documented review. Keep
   `policy.releaseApproved=false` while evaluation is incomplete.
5. Run portable checks, a complete native workflow, isolated-server integration
   and the device checklist. Record evidence and limitations in release records.
6. Review licensing, vulnerabilities, complete corresponding source/SBOM/notices,
   signatures and device evidence. Obtain explicit owner permission to publish.
   In a later protected PR, set `policy.releaseApproved=true` and complete
   [release-approval.json](../config/release-approval.json) schema 2: `approved`,
   candidate run/attempt/commit, SHA-256 of both `verified-build.zip` and the MSI,
   upstream commit, independent audit digest, device record and owner approval.
   The device JSON must record `result=passed` and that exact `installerSha256`.
   Approval-only edits do not require rebuilding or modifying the signed bundle.
7. Dispatch `Publish explicitly approved build` from the reviewed approval commit
   using the approved earlier run ID. The owner must approve the paused release
   environment job manually, even when they dispatched it. The publisher checks
   main ancestry, exact run attempt, signed commit/workflow/ref, original artifact
   and bundle digests, internal checksums, current source/dependency/security pins,
   source-inventory policy fingerprints and required installer/SBOM results.
   Build-time approval flags are historical; the later approval authorizes the
   exact bytes. Compiler/runtime/packaging/verification policy changes need a new
   validated candidate, with checkpoint reuse where safe. If main advances while
   publication is pending, redispatch and review current policy. The release tag
   targets the candidate commit; earlier releases remain retained.

The approval file and release flag are currently disabled. These instructions do
not authorize publication. The policy was tested with mocked artifacts/APIs;
actual release creation has not been performed.

The publisher produces an unsigned, clearly unofficial release. Where a trusted
Authenticode signing service is needed, integrate it only after reviewing its
key custody and approval boundaries; signing must precede final hashes/attestation
and rerun integrity checks. Never distribute a PFX or install a self-signed root.

## Failure triage

| Failure | Evidence / action |
| --- | --- |
| Runner unavailable / tools missing | Verify public/private runner entitlement and current image inventory. Use an isolated native ARM64 larger runner if necessary. Do not change target to x64. |
| Download/hash/signature failure | Stop; compare official supplier announcements and recorded pins. Do not update a checksum merely to pass. |
| Source tag mismatch | Treat as a moved-tag/security event. Verify the new official identity and document review. |
| Patch context failure | Compare immutable upstream revisions and upstream PRs. Manually revise/remove a reviewed patch. |
| vcpkg dependency failure | Read buildtrees logs and pinned recipe; inspect ARM64 support, upstream security patches and Qt module versions. |
| Qt/Nextcloud compile failure | Read first error in build.log and CMakeConfigureLog.yaml; avoid broad application patches. |
| CTest failure | Read ctest.xml and actual test output. Reproduce environment/date/timezone-sensitive cases; do not copy unrelated port fixes without review. |
| PE/import failure | Identify the exact importing file and DLL; rebuild the dependency for ARM64 or fix deployment. Never rewrite machine headers. |
| MSI conversion/install failure | Inspect retained authoring, MSI properties/Binary audit and msiexec logs. Reassess new upstream custom actions/scope changes. |
| Startup failure | Review isolated startup log, QML/TLS/platform deployment and native runtime dependencies. Do not use the runner's dependency PATH as a fix. |
| Disk/time exhaustion | Qt source builds can exceed hosted limits. Capture evidence and use a suitably sized disposable ARM64 runner. |

New sealed checkpoints and package artifacts retain 90 days; diagnostics may
retain 30 days and older artifacts keep their original expiry. Download build
evidence before it expires. Review Action SHA updates manually against official
tags, and retain source/patch provenance for released versions.

## Official ARM64 migration

When upstream publishes an ARM64 client, verify the official signature, supported
features, update channel and minimum Windows version. Test migration in a disposable
VM with the same account/VFS layout, close the app/Explorer shell extensions, preserve
configuration and an independent data backup, then use upstream's installer guidance.
Do not assume an open/closed issue or an ARM64 source marker proves a supported
installer. Once migration is validated, stop local builds/publication and archive
this orchestration's history and previous release evidence.
