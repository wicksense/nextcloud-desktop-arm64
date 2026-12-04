# Build performance and dependency cache

## Decision, 2026-12-04

Keep patched source Qt 6.11.2 as the supported build input. Persist each finished
vcpkg binary package immediately, independently of the eventual client result.
Split the source dependency graph into Base, an SVG/tool smoke test, QML/Quick and remaining packages on
fresh native `windows-11-arm` runners, then verify a warm graph. A separate workflow builds the client.
Do not terminate an existing source build to deploy these changes.

## Official precompiled Qt evaluation

Qt's [official ARM64 repository](https://download.qt.io/online/qtsdkrepository/windows_arm64/desktop/qt6_6112/qt6_6112/)
provides `qt.qt6.6112.win64_msvc2022_arm64`, version
`6.11.2-0-202608131017`. Its base group contains Qt Base, SVG, Declarative, Tools,
translations and documentation. Separate ARM64 modules include Qt5Compat,
ShaderTools, WebSockets and HttpServer. The required module families are available;
Qt Creator, examples, debug symbols and unrelated addons need not be installed.
Metadata alone does not validate the runtime or prove binary/source correspondence.

The retrieved Updates.xml SHA-256 was
`791b3625df6f0e9a089b6d9d27cad319f00856a4b5261cff0a806a472c763a06`.
Two archives were downloaded directly through official Qt distribution URLs,
checked against their `.sha256` sidecars, extracted, and inspected without execution:

| Archive | Bytes | SHA-256 |
| --- | ---: | --- |
| Qt Base ARM64 | 35,704,870 | `4aa19ef0f205a6f17eee9de4edf3ac0cd537212ac5e7798615910c2fa1cce095` |
| Qt Declarative ARM64 | 170,338,226 | `703eceac185c6b9c3e2cc13d6287b46c537d2ee8ec8273311e5f5c973c5e9700` |

All 320 PE executables/DLLs in those two archives identify as AA64, including
moc, rcc, qmlcachegen, qmltestrunner, Qt Quick Controls and the OpenSSL TLS plugin.
Both debug/release DLLs are supplied. No runtime or link test of this SDK was
performed. The initial import auditor rejected two PrintSupport DLLs because they import
Windows `WINSPOOL.DRV`. That is a valid system library, not an SDK defect; the
auditor now accepts `.drv` module names and checks app-local driver architecture.
The sidecar checks are supplier integrity checks, not independent authentication.

The extracted configuration reports shared Qt, Schannel and runtime-loaded OpenSSL
3. QtCore imports Windows `icuuc.dll`, unlike the vcpkg ICU79 closure. Qt's archive
includes supplier SPDX inventories and bundled third-party attribution metadata.
Qt's [Windows 6.11 configuration](https://doc.qt.io/qt-6.11/windows.html) supports
ARM64/MSVC2022. Microsoft's [ABI policy](https://learn.microsoft.com/en-us/cpp/porting/binary-compat-2015-2017)
permits VS2022 library inputs with the newer VS2026 linker/CRT, subject to its
restrictions, notably matching `/GL`/LTCG tools. This is compatibility evidence,
not a successful application link or feature test.

A hybrid must build QtKeychain, KArchive and KDSingleApplication against **one**
Qt SDK, preserve native OpenSSL/libp11, and prevent vcpkg installing a second Qt.
It needs reviewed Qt-provider overlay ports or an external-Qt dependency manifest;
adding the SDK to PATH over existing vcpkg Qt risks incompatible duplicate DLLs.
Packaging must use that SDK's windeployqt/QML tree, copy TLS backends, retain
licenses/SBOMs, and repeat architecture, loader, credential/TLS and MSI checks.
[Qt's licensing documentation](https://doc.qt.io/qt-6/licensing.html) describes
LGPLv3/GPLv3 and third-party obligations; tools and HttpServer have GPL terms.
Using official binaries does not remove corresponding-source, notice or relinking
obligations. Redistribution still requires the independent review and approval.

**Adoption blocked:** Qt Base's bundled SPDX inventory names source revision
`ef55f427f2c8b410d34f8a7681020a3000cf6866`. Its
[HSTS implementation at that revision](https://github.com/qt/qtbase/blob/ef55f427f2c8b410d34f8a7681020a3000cf6866/src/network/access/qhsts.cpp)
erases an expired policy before reading it for persistent-store notification.
This is the use-after-erase addressed by the retained
[official Nextcloud dependency patch](../patches/dependencies/0001-qtbase-hsts-expired-policy.patch).
There is no verified evidence that the supplied binary contains the fix despite
its source inventory. Do not silently drop this security fix for speed. A future
approved SDK must contain the fix, or build a compatible patched QtNetwork with
its full private-ABI and deployment checks. No prebuilt Qt fast path is enabled.

## Per-package persistence and trust

[build-dependencies.yml](../.github/workflows/build-dependencies.yml) is a manually
triggered, default-branch-only producer. It executes pinned dependency recipes,
never Nextcloud source, tests or packaging. The local JavaScript action supplies
the runner's ephemeral artifact token to the pinned official GitHub uploader;
no npm installation, new PAT, account secret or additional service is required.

vcpkg uses `clear;files,<short physical cache>,readwrite`. Microsoft stores
`<first two ABI characters>/<ABI>.zip`, atomically publishing each completed
archive. The supervisor detects these archives and uploads each as a separate
immutable artifact, with compression disabled because vcpkg already compressed it.
Source and build-tool download archives are saved once by content hash before the associated binary is
published. Restores recover sources too, so the client evidence bundle retains
available corresponding-source inputs. Recipes and SPDX inventories remain the
source/hash authority; this is not a declaration of complete license compliance.

Only artifacts from this repository's dependency workflow, `workflow_dispatch`,
actual default branch and same head repository are accepted. Failed, timed-out and
still-running producer runs are eligible: already-uploaded packages remain valid.
PR/client/candidate-run artifacts are never accepted, including artifacts with
identical names. Those jobs cannot poison accepted caches even when a candidate
build executes code under the default branch's ref. No release job reads a cache.
Default-branch workflow/config changes remain a maintainer trust boundary.

Each restored artifact is checked against GitHub's SHA-256 digest before extraction.
The outer archive must contain exactly one expected file, with bounded sizes and
safe names; the artifact access token is removed on cross-host download redirects.
Binary ABIs additionally enforce vcpkg's compiler/triplet/features/dependency inputs.
An ABI hash is not a signature. Artifacts rely on GitHub and trusted producer code;
no claim of independently authenticated or reproducible package binaries is made.

Namespace inputs include registry/tool pins, Qt recipe, dependency features,
triplet, dependency preparation script and dependency patches. Application version
changes alone do not invalidate the dependency namespace. vcpkg's own compiler
fingerprint rejects archives made with incompatible serviced runner compilers.
Partial restore is normal; missing/expired/incompatible packages build from source.

Each completed upload survives later failure or hard timeout. A package still
compiling, or an upload interrupted before finalization, is not recoverable.
These are binary-package checkpoints, not object-file/compiler checkpoints.
The old running workflow has no uploader and cannot retroactively gain persistence.

Artifacts retain for 30 days, subject to repository policy/deletion/storage limits;
this is bounded persistence, not permanent storage. Reused old artifacts are not
silently republished to extend their lifetime. Rebuild expired packages as needed.
This deliberately avoids vcpkg's removed `x-gha` backend, broad mutable directory
cache snapshots, new external package feeds and cache write privileges in client
jobs. No billing settings or paid storage allowances are changed.

## Feature and resource review

QtBase defaults were already disabled and explicitly selected. Release-only
`arm64-native` avoids compiling the Debug configuration. No Qt WebEngine, Charts,
3D, Multimedia, examples, docs or LLVM/QDoc is requested by the selected graph.
QtDeclarative is essential for Nextcloud's QML/Quick UI, controls and QuickTest.
ShaderTools/SVG are required transitive inputs. Qt5Compat is used by client/tests;
HttpServer/WebSockets support upstream tests and network functionality. HttpServer
is kept even though upstream calls it optional, to preserve test coverage.

The **pinned 6.11.2** QtTools recipe (not the registry HEAD 6.12 recipe) makes
`linguist` depend on `designer`. Linguist provides translations; KArchive's
translations also request it. Designer is therefore extra build tooling, not an
accidentally selected Qt default. Removing it needs a reviewed packaging-only
QtTools patch proving lrelease/lupdate/translations still work. No such feature
removal is made here. All Qt Quick styles remain enabled.

Actual public runner evidence from the earlier run: 4 logical CPUs, 17,169,387,520
bytes physical memory, native ARM64 MSVC host/target. Parallelism was already four
for both vcpkg and client Ninja, with no second build of the same host architecture.
New jobs retain that cap; manual dispatch can select 1–4 to compare memory pressure.
Each dependency producer samples system CPU busy time and available memory every
15 seconds. These are whole-runner counters, not unsupported claims about compiler
utilization. Cold-run CPU saturation/paging cannot be diagnosed from runner specs
alone. `resources.jsonl` and `benchmark.json` supply evidence for tuning.

Sequential Base/QML/full jobs honor Qt's dependency graph and give each phase its
own hosted job time budget. They do not pretend QtDeclarative can compile before
QtBase. Per-package artifacts connect the jobs. A single package exceeding its
job budget still needs targeted diagnosis or a suitably sized native runner.

## Benchmarks and operations

Dispatch **Native ARM64 dependency cache and benchmark** with `cold=true` for a
cold graph. Later phases may restore packages from that same run; earlier runs are
ignored. After the complete graph, `warm` restores on another clean runner and
passes `--only-binarycaching`: any missing ABI fails rather than hiding a rebuild.
A successful producer completion triggers the separate client workflow. Use `cold=false` for normal retries.
The separate **Benchmark native ARM64 Base cache** dispatch measures the complete
Base graph on a fresh native runner as soon as that phase has finished; it also
forbids source fallback. This gives an earlier real comparison while QML is still
compiling, without interrupting either producer or the original client build.
The client workflow's `source_only=true` and local `-SourceOnly` preserve the
original uncached source path. Full verification and publication policy are intact.

Each phase records restore/network wall time, vcpkg time, upload time/bytes,
restored/new package counts, mean CPU busy time and minimum available memory.
Compare the sum of cold vcpkg phase times with warm vcpkg time, and report total
workflow time separately because runner queues/download/upload costs differ.
Do not compare a failed partial graph with a successful full graph as a speedup.

| Measurement | Observed result |
| --- | --- |
| Earlier public cold run 47324164994 | 48m48s to failure during QtDeclarative; incomplete graph |
| Full cold dependencies, run 47333014640 | All 38 packages completed at 13:57:44 UTC, about 98 minutes after dependency installation began; no cache |
| Same run, client configuration | Stalled at first SVG icon from 13:58:39 to the configured six-hour limit at 18:18:31 UTC |
| Native foundation cache-only probe | 18.08 seconds vcpkg invocation; 59.78 seconds broader cache transfer/validation; 9 packages installed with compilation forbidden |
| Official Base + Declarative archive download/hash check | 6.68 seconds locally; excludes extraction, remaining modules, application build/tests; not a usable secure build benchmark |
| Staged Base cache-only probe | 25 packages; 86.31 seconds transfer/verification + 24.32 seconds vcpkg; no package compilation |
| Early native SVG tool check | Passed after 25 cache hits and one Qt SVG source build; renderer produced a 16x16 PNG |
| Resumed staged source graph | Base, QML and full dependency jobs completed; all 38 packages retained across bootstrap failures |
| Fresh-runner warm full graph, run 47414027168 | All 38 packages restored; 266.06 seconds transfer/verification + 39.01 seconds vcpkg; source compilation forbidden |

The full dependency setup fell from approximately 98 minutes cold to 5m05s
cached, about 19 times faster for this measured graph. This comparison includes
cache transfer/verification and vcpkg setup, and excludes application compilation,
tests, MSI creation and runner queue time. This was the initial feature selection;
the subsequent client compilation identified a missing session-management feature.
The corrected graph requires new Qt ABIs and a new warm measurement, as described
below. No successful installer is claimed yet.

Initial live cache validation: producer
[47393269373](https://github.com/wicksense/nextcloud-desktop-arm64/actions/runs/47393269373)
uploaded packages before its Base job finished. A separate Linux download verified
GitHub digests and restored four binary packages plus three download archives (two source inputs and the
existing recipe-pinned Strawberry Perl build tool) in
27.66 seconds. The restored cmocka DLL is AA64. This demonstrates incremental
artifact availability and the reader, not Windows installation or a full warm
dependency benchmark. Portable regression tests cover embedded ABI and
architecture mismatch rejection; earlier suites also passed on the native runner.

The first producer failed after 6m28s when `--clean-after-build` deleted an
archive while the uploader read it. Nine binary checkpoints remained finalized,
including OpenSSL. A confirmed empty 22-byte download artifact from that race was
removed; no invalid artifact was consumed. Cleanup now removes build trees and
package staging directories while retaining downloads for persistence/evidence.
The prior namespace is explicitly allowed as a reviewed migration: only cleanup
behavior changed; pinned recipes, patches, features, compiler and triplet remain
identical, and embedded package ABI/architecture plus vcpkg's checks still apply.
A retry uses those valid packages rather than rebuilding them.

The first 25 resource samples cover foundation packages, not QtDeclarative:
mean whole-runner CPU busy time was 65.91%; minimum available physical memory was
12,399,865,856 bytes of 17,169,387,520. No physical-memory pressure was observed in
that interval. This does not establish the cause of the old Qt build's long run.

## Native subset benchmark and original hang diagnosis

[Native cache-only run 47395778299](https://github.com/wicksense/nextcloud-desktop-arm64/actions/runs/47395778299)
succeeded on a fresh native ARM64 runner. Nine packages (cmocka, OpenSSL, pkgconf,
SQLite, zstd and four vcpkg helpers) were installed with `--only-binarycaching`.
Their accumulated cold processing times in the failed producer were about
5m40s (rounded log values). The warm vcpkg invocation took 18.079912 seconds,
including compiler detection; extraction itself reported 1.2 seconds and package
installation 323ms. Transfer/digest verification took 59.776866 seconds for the
broader available cache: 14 binaries and 20 source/tool inputs. These scopes
differ; do not treat 18 seconds as the full workflow or Qt restore time. All 12
PE files in the installed subset were AA64. The existing failed-run checkpoints
were genuinely reused; no package source compilation was allowed.

The original uncached run was not manually cancelled. Its configured six-hour
limit stopped it at 18:18:31 UTC; diagnostics were retained. QtBase took about
20 minutes, QtDeclarative about 45 minutes, and all 38 dependencies completed
in about 98 minutes. The next four hours were spent in the first SVG conversion
inside Nextcloud's CMake configure step. This revises the initial assumption that
Qt compilation accounted for the entire five-hour duration.

The custom renderer uses QGuiApplication outside Qt's installed tool directory.
Qt's [exact platform initialization source](https://github.com/qt/qtbase/blob/ef55f427f2c8b410d34f8a7681020a3000cf6866/src/gui/kernel/qguiapplication.cpp)
shows a modal MessageBox on Windows when a release process has no console and
cannot initialize a platform plugin. Upstream's SVG execute_process suppresses
output/errors and has no timeout. This is consistent with the hang; the old run
has no plugin trace proving the precise loader failure.

The build now supplies the pinned Qt plugin/QML paths to build tools and tests,
and runs a diagnostic renderer smoke test before client configuration. The smoke
test has an outer 45-second limit and verifies a 16x16 PNG. The renderer has its
own 30-second deadline covering Qt initialization, rendering and shutdown, so
subsequent CMake SVG calls cannot silently wait for hours. Installed-client
verification clears build plugin/QML paths before testing the packaged client.
The native renderer smoke test subsequently passed; see the measured results below.

## Workflow isolation correction

GitHub's artifact upload token is scoped to a workflow run. Placing a reusable
client job in the dependency workflow would let application build code upload
artifacts into an otherwise trusted producer run. Read-only repository permissions
do not prevent that. The first design had this flaw; it was found during review
and corrected before enabling the final producer-only workflow.

[build-dependencies.yml](../.github/workflows/build-dependencies.yml) now contains
only dependency compilation, reviewed local icon code and a synthetic SVG fixture.
It exposes the `cache-producer-v2` job boundary and never calls a client workflow.
[build-after-dependencies.yml](../.github/workflows/build-after-dependencies.yml)
uses `workflow_run` to launch the client in a **different run** after producer
success. Its artifacts are never cache inputs. A regression check enforces this
separation. The explicit publication workflow still requires a separately approved
manual native build; automatic candidate runs do not approve releases.

The reader requires the producer-only boundary and rejects unknown job names.
Three reviewed bootstrap runs have explicit run/commit/time snapshots in
[cache.json](../config/cache.json); all completed with every client job skipped.
Only artifacts created and last updated strictly before their frozen cutoffs are
accepted. Later reruns or a client cannot extend these immutable snapshots.
The last bootstrap producer completed all dependency phases and then failed a
warm-restore scope check. Its dependency-only snapshot was reviewed and frozen
at the full dependency job's completion. The warm scope was corrected to include
retained packages from earlier approved epochs. No running build was cancelled.
GitHub timestamps/digests and artifact immutability remain trust assumptions, not
independent proof of trustworthy binaries.

Cache namespace inputs exclude retention, boundary markers, migration snapshots
and compatible-namespace policy, which do not change compiled library inputs.
Library recipes, patches, manifest features, triplet, compiler ABI and the
dependency preparation script still govern compatibility. This avoids rebuilding
dependencies merely to tighten a cache access policy. The prior namespace is
explicitly retained when adding the SVG-only phase: its library inputs are unchanged.

## Qt Base and renderer measurements

[Base cache-only run 47404536591](https://github.com/wicksense/nextcloud-desktop-arm64/actions/runs/47404536591)
restored all 25 requested packages with source fallback forbidden. Transfer and
verification took 86.3133398 seconds for 25 binaries and 64 source/tool inputs.
The vcpkg invocation took 24.3229576 seconds, including compiler detection; archive
extraction reported 7 seconds. Package installation reported 630ms for QtBase
after the shared extraction phase. These timings cover the Base graph, not QML,
the application, tests or packaging. The original cold full dependency graph took
about 98 minutes; the complete cached measurement is recorded below.

[Early renderer run 47403915123](https://github.com/wicksense/nextcloud-desktop-arm64/actions/runs/47403915123)
also succeeded natively. It restored the same 25 packages, source-built Qt SVG,
compiled the renderer with native ARM64 MSVC and passed the synthetic 16x16 PNG
smoke test. Its dependency invocation was 72.9166323 seconds, with four compiler
processes configured. This confirms the fixed initialization can render on the
runner; the complete client configure/build and installer remain separate checks.

The portable regression suite now has 27 passing tests, including
workflow-run separation, frozen timestamp cutoffs, source name validation, digest
and embedded architecture/ABI checks. The full Base and renderer probes used
reviewed frozen bootstrap snapshots; application build artifacts cannot extend them.

The native GUI verifier was tightened after reviewing deployment source. Qt's
[6.11.2 windeployqt code](https://github.com/qt/qtbase/blob/v6.11.2/src/tools/windeployqt/main.cpp)
deploys only qwindows by default. The package now explicitly includes its
source-built qoffscreen backend for the headless startup check. Verification
requires the version/platform startup log, then sends upstream's `--quit` command
from a second instance and requires the primary process to exit normally. A
blocked error dialog cannot pass on liveness alone. These installed-client checks
still await an actual installer build; the synthetic renderer has passed.

The SDK inspection also exposed a checker bug: Qt PrintSupport legitimately
imports `WINSPOOL.DRV`, which Microsoft documents as the
[OpenPrinter runtime library](https://learn.microsoft.com/en-us/windows/win32/printdocs/openprinter).
The auditor now supports DLL/DRV imports, continues checking their availability,
and checks architecture for any app-local DRV. Regression cases reject missing
system drivers, x64 app-local drivers and unexpected import extensions.

## Complete cached graph and client retry

[Full cache-only run 47414027168](https://github.com/wicksense/nextcloud-desktop-arm64/actions/runs/47414027168)
passed on a fresh native Windows ARM64 runner with package compilation forbidden.
It restored all 38 binary packages and 77 source/tool inputs. Download and digest
verification took 266.0581513 seconds; the vcpkg invocation took 39.0108783 seconds.
The measured dependency stage after restore, including preparation, took
54.065699 seconds. These scopes overlap: do not add the vcpkg invocation to that
54-second measurement. No new packages were compiled or persisted by this probe.

The successful source Base phase sampled mean whole-runner CPU busy time of
84.55%, with a minimum 11.08 GiB physical memory available. Four compiler processes
were configured. That phase shows no physical-memory pressure; it does not prove
every QML compilation phase is CPU saturated. Raising parallelism above the four
runner CPUs has no supporting measurement here.

The completed QML source phase in
[run 47397920938](https://github.com/wicksense/nextcloud-desktop-arm64/actions/runs/47397920938)
restored 25 packages and built/persisted four more. Its vcpkg invocation took
2035.8878203 seconds (33m56s), with 91.66% mean whole-runner CPU busy time and
a minimum 10.91 GiB physical memory available. This more expensive phase also
shows CPU use close to the four-core limit without physical-memory pressure.

[Client run 47414022103](https://github.com/wicksense/nextcloud-desktop-arm64/actions/runs/47414022103)
restored the cache in 4m09s, passed the real upstream SVG smoke/configuration, and
started native compilation. It failed because the local ICO helper parsed ECM's
`-r PNG` as a boolean and rejected the largest shell-state PNG. The helper now
accepts that filename and retains all six original PNG payloads, including the
1024px raw image. A regression test uses the failing command shape and verifies
every embedded image byte. The cached client retry remains separate from the
successful dependency benchmark; application tests and installer checks are not
declared successful before they run.

## Corrected Qt feature selection

[Client retry 47419226205](https://github.com/wicksense/nextcloud-desktop-arm64/actions/runs/47419226205)
passed shell icon generation and compiled over 550 build tasks, then failed at
upstream `app.isSessionRestored()`. Our explicit QtBase feature list had omitted
`sessionmanager`, hiding that public Qt API. The fix enables the standard feature;
no Nextcloud source change or feature removal is used to bypass the error.

The same review restores `opengl` and `async-io`, enabled in the official ARM64
SDK's Qt feature headers, to preserve standard graphics fallback and asynchronous
I/O capabilities. Qt Concurrent already selects `future` transitively. Windows
D-Bus and unused SQL server drivers remain excluded; they are not dependencies
of this client's Windows implementation. The OpenGL ports copy native import
libraries from the installed Microsoft Windows SDK and retrieve hash-pinned
Khronos headers; no new third-party runtime binary distribution is introduced.

A local Qt API preflight now compiles and links session-management/OpenGL calls
immediately after Base installation, before the expensive QML phase. It executes
no application code and is not shipped. Changing Qt features changes the cache
namespace and vcpkg dependency ABIs. The prior namespace remains readable for
unchanged non-Qt packages and source inputs; stale Qt ABIs cannot satisfy the new
graph. Qt and its dependants must be rebuilt rather than relabeling old archives.
The initial 38-package timing remains historical evidence; it is not a benchmark
of the corrected functional build. A new producer run includes warm verification
and launches the client separately after success.

## Corrected graph: measured successful run

[Producer run 47423275878](https://github.com/wicksense/nextcloud-desktop-arm64/actions/runs/47423275878)
passed every stage, including the native session-management/OpenGL compile/link
preflight and SVG rendering. It ran from 20:54 to 22:28 UTC on 2026-12-04,
approximately 94 minutes including repeated cache transfers, all source phases
and the final warm job. This was a resumed rebuild of changed Qt inputs, not a
fully cold graph: unrelated binary packages and source/tool downloads were reused.

| Corrected phase | vcpkg time | New binary ABIs | Mean runner CPU | Minimum available RAM |
| --- | ---: | ---: | ---: | ---: |
| Base | 14m46s | 1 | 82.09% | 11.40 GiB |
| QML | 47m59s | 3 | 92.72% | 10.74 GiB |
| Remaining dependencies | 6m45s | 7 | 73.85% | 11.21 GiB |

The separate SVG phase also passed. The new source packages were persisted while
the producer ran. The fresh-runner warm gate restored 50 binary archives across
current/retained epochs; 12 are superseded Qt variants. vcpkg selected and
installed exactly **38 required packages**, with `--only-binarycaching`; no
dependency source compilation occurred in that warm test. The new QtBase features
and public API link test both passed.

Transfer/digest verification took 145.4506525 seconds. Preparation, vcpkg and the
Qt preflight took another 75.1960253 seconds, totaling **3m41s**. The vcpkg call
alone took 45.3987534 seconds, including its reported 18-second shared extraction.
Do not add that nested invocation time to the 75-second measurement. Transfers
vary: the subsequently triggered client restored its cache in 5m24s. No matched
fully cold benchmark of the corrected graph or complete installer time is claimed.

The producer-only boundary was accepted by the separate client workflow, which
automatically started [run 47438468033](https://github.com/wicksense/nextcloud-desktop-arm64/actions/runs/47438468033).
Client compilation, upstream tests and installed MSI verification remain separate
gates; dependency success does not establish their result.
