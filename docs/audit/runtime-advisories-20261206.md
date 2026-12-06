# Shipped runtime advisory review — 2026-12-06

This review uses the superseded candidate's actual MSI inventory, PE imports,
versioned supplier SBOMs and Microsoft signature/version receipts. It does not
infer shipping from the list of 39 installed build packages. No dependency
version, source, patch or compiler triplet changed. The replacement candidate
must retain its own inventory and undergo independent re-review. This is a
bounded advisory assessment, not certification that every embedded component is
free of vulnerabilities.

## Actionable findings requiring follow-up

**XZ / liblzma 5.8.4.** Official [XZ security notices](https://tukaani.org/xz/#_security_issues)
and the [5.8.5 release](https://github.com/tukaani-project/xz/releases/tag/v5.8.5)
(2026-12-03) identify three issues affecting the shipped version:

| Advisory | Trigger / impact | Applicability evidence |
| --- | --- | --- |
| GHSA-vhhh-g38j-pr8q | LZMA2 encoding can corrupt output; unusual small dictionaries can permit invalid reads. | KF6Archive imports `lzma_easy_encoder` and `lzma_raw_encoder`; library presence is confirmed. Inspected Nextcloud callers use GZip and ZIP/Deflate, not LZMA2. |
| GHSA-6237-3fq8-r2hg | x86 BCJ filtering with a single buffer exceeding 4 GiB can deadlock or corrupt data. | ARM64 does not itself exclude an x86 *data* filter. No Nextcloud XZ/filter invocation was found. |
| [GHSA-jvh7-x64f-69mg](https://github.com/tukaani-project/xz/security/advisories/GHSA-jvh7-x64f-69mg) | Reinitializing the threaded encoder with changed block size can overflow; other reinitialization states can corrupt output/deadlock. | No shipped image imports `lzma_stream_encoder_mt`. Static transitive behavior still warrants review. |

Only KF6Archive.dll imports liblzma in the actual 122-image payload. In pinned
Nextcloud source, the two KCompressionDevice calls explicitly select GZip for
E2EE metadata; the GUI debug-log export writes KZip. Official KArchive v6.32.0
[kcompressiondevice.cpp](https://github.com/KDE/karchive/blob/v6.32.0/src/kcompressiondevice.cpp)
and [kzip.cpp](https://github.com/KDE/karchive/blob/v6.32.0/src/kzip.cpp)
confirm the explicit GZip path and ZIP's Deflate implementation. Neither normal
sync nor inspecting a filename automatically decompresses its contents. This is
source-level evidence of limited exposure, not proof that every future or hidden
path is unreachable. **The advisories remain open; they are not marked fixed.**

Follow-up: have the independent reviewer assess this reachability evidence. If
updating is required before personal use, scope a separately verified liblzma
security update and its dependent KArchive package; do not rebuild Qt merely for
an encoder fix or reuse an obsolete ABI seal for changed bytes. Current targeted
N-01/N-02 testing continues with the explicitly requested 39 verified packages.

**HarfBuzz 15.1.0.** Official [15.2.0 release notes](https://github.com/harfbuzz/harfbuzz/releases/tag/15.2.0)
include malformed-font crash/hang/memory-use fixes and fixes in GPU/vector
libraries. The payload has the core harfbuzz.dll, not separate GPU/vector
libraries. The earlier published
[pre-context over-read advisory](https://github.com/harfbuzz/harfbuzz/security/advisories/GHSA-q4gc-p4hh-3765)
affects older versions; its advisory record was retained for comparison. The
new maintenance fixes are a follow-up review/update item, not evidence of a
confirmed exploit through the current sync UI. Do not equate “no new CVE number”
with absence of a defect.

## Other shipped component families checked

| Runtime / supplied version | Primary sources / assessment |
| --- | --- |
| Qt Base/Declarative/SVG/ShaderTools/5Compat/WebSockets 6.11.3 | [Qt security index](https://www.qt.io/security-advisories) reviewed against actual modules. Existing pinned HTTP-response-limit and VectorImage backports remain mandatory. Qt5Compat fixes included in 6.11.3 remain documented in the security lock. WebEngine, Multimedia and CoAP advisories do not apply through absent modules; standalone Brotli is assessed separately below. No new Qt rebuild is proposed. |
| OpenSSL 3.5.10, including legacy provider | [Official 3.5 advisories](https://openssl-library.org/news/vulnerabilities-3.5/) and [3.5.10 notes](https://github.com/openssl/openssl/releases/tag/openssl-3.5.10): selected release includes the November fixes. No newer applicable advisory was identified in those checked sources. |
| Brotli 1.2.1 | [Official release](https://github.com/google/brotli/releases/tag/v1.2.1) / [Google's CVE record](https://www.cve.org/CVERecord?id=CVE-2026-111497): this is the fix version for the decoder overflow. Qt WebEngine's bundled copy is absent. |
| zlib 1.4 | [Official release/security list](https://zlib.net/) includes CVE-2026-85091 and related inflate/deflate fixes. Current shipped version matches. |
| libpng 1.6.59 | [Maintainer news](https://libpng.com/pub/png/pngnews.html) identifies this release as fixing CVE-2026-46675. The port revision is also retained in the SBOM. |
| libjpeg-turbo 3.2.1 | [Official release notes](https://github.com/libjpeg-turbo/libjpeg-turbo/releases/tag/3.2.1) contain the preceding PNG loader and other hardening fixes. Payload is jpeg62.dll, not the command-line image tools. |
| PCRE2 10.49 | [Official security release](https://github.com/PCRE2Project/pcre2/releases/tag/pcre2-10.49) fixes GHSA-r9hj-j2rw-4q3m; preceding 10.48 fixes are included. Actual payload uses pcre2-16.dll. |
| FreeType 2.15.0 | [Maintainer release page](https://freetype.sourceforge.net/) checked; this release follows the 2.14.3 security maintenance release. Its external zlib/Brotli/PNG dependencies retain their own versions above. |
| ICU 79.1 | [Official security information](https://icu.unicode.org/security) and [release](https://github.com/unicode-org/icu/releases/tag/release-79.1) checked; no concrete newer applicable advisory identified there. |
| SQLite 3.54.1 | [Official change log](https://www.sqlite.org/changes.html#version_3_54_1): the 3.54.1 heap-buffer fix concerns 32-bit builds; this payload is ARM64. CLI-only issues do not imply a shipped sqlite3.exe (none ships). |
| libp11 0.4.21 | [Official notes](https://github.com/OpenSC/libp11/releases/tag/libp11-0.4.21) include ENGINE lifetime/race and provider fixes. Original source hash/signature/provenance treatment remains unchanged. |
| KArchive 6.32.0 | [KDE advisories](https://kde.org/info/security/) checked. Ark is a separate application and is absent; do not assign its advisories to KArchive solely by name. Its transitive liblzma finding above remains open. |
| bzip2 1.0.8; zstd 1.6.0 | [bzip2 maintainer page](https://sourceware.org/bzip2/) and [zstd security advisories](https://github.com/meta/zstd/security/advisories) checked; no concrete newer applicable issue identified in these sources. |
| md4c 0.6.0; double-conversion 3.4.0; QtKeychain 0.18.0; KDSingleApplication 1.2.1 | Maintainer [md4c change log](https://github.com/mity/md4c/blob/master/CHANGELOG.md), [double-conversion](https://github.com/google/double-conversion), [QtKeychain](https://github.com/frankosterfeld/qtkeychain) and [KDSingleApplication](https://github.com/KDAB/KDSingleApplication) sources checked. No specific applicable new advisory established; this does not certify these libraries. Device testing must still exercise Windows credential storage and single-instance behavior. |
| Microsoft app-local CRT 14.52.37029.0; dxcompiler 1.9.2602.17; dxil 101.6.2112.13 | Preserved receipts confirm exact Microsoft signatures and bytes from the pinned compiler/SDK. [Supported CRT guidance](https://learn.microsoft.com/en-us/cpp/windows/latest-supported-vc-redist) and [DXC release notes](https://github.com/microsoft/DirectXShaderCompiler/releases) reviewed. A newer DXC feature release alone is not proof of a security defect in this SDK redistributable. No applicable MSRC issue was established by this bounded review; repeat exact-version MSRC assessment for the replacement payload before production approval. |

Build-only ports (CMake/vcpkg helpers, pkgconf, ECM, CMocka and translation tools)
are not treated as shipped runtime DLLs. Qt's embedded third-party component
inventory remains in the combined SBOM for independent assessment. No download,
public source listing, signature or CI success is treated as sufficient evidence
that a component is trustworthy.
