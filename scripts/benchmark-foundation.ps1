# SPDX-License-Identifier: GPL-2.0-or-later
# Small native cache-only probe, useful before a long Qt build has finished.
[CmdletBinding()]
param([Parameter(Mandatory)][string]$WorkDir, [Parameter(Mandatory)][string]$CacheDir)
. "$PSScriptRoot/common.ps1"
$WorkDir = [IO.Path]::GetFullPath($WorkDir)
$CacheDir = [IO.Path]::GetFullPath($CacheDir)
if ($CacheDir.IndexOfAny([char[]]";,`r`n") -ge 0) { throw 'Unsafe cache path.' }
New-Item -ItemType Directory -Force "$WorkDir/logs" | Out-Null
Start-Transcript "$WorkDir/logs/build.log"
try {
    Enter-NativeToolchain
    $lock = Read-Lock
    $vcpkg = "$WorkDir/vcpkg"
    Get-PinnedRepository $lock.vcpkg.repository $lock.vcpkg.commit $vcpkg
    Get-VerifiedDownload $lock.vcpkg.tool.url $lock.vcpkg.tool.sha256 "$vcpkg/vcpkg.exe"
    $env:VCPKG_ROOT = $vcpkg
    $env:VCPKG_DOWNLOADS = "$WorkDir/downloads/vcpkg"
    $env:VCPKG_BINARY_SOURCES = "clear;files,$CacheDir,read"
    $timer = [Diagnostics.Stopwatch]::StartNew()
    Invoke-Checked "$vcpkg/vcpkg.exe" @('install', '--classic', '--only-binarycaching',
        '--triplet=arm64-native', '--host-triplet=arm64-native', "--overlay-triplets=$script:ProjectRoot/config",
        "--x-install-root=$WorkDir/deps", '--disable-metrics', 'cmocka', 'openssl', 'pkgconf', 'zstd', 'sqlite3')
    @{ scope = 'foundation subset; not the full Qt graph'; elapsedSeconds = $timer.Elapsed.TotalSeconds
       sourceBuildsPermitted = $false; processArchitecture = [Runtime.InteropServices.RuntimeInformation]::ProcessArchitecture.ToString() } |
        ConvertTo-Json | Tee-Object -FilePath "$WorkDir/logs/benchmark.json" | Write-Host
    Invoke-Checked python @("$PSScriptRoot/pe_audit.py", "$WorkDir/deps/arm64-native", '--output', "$WorkDir/logs/architecture.json")
} finally { Stop-Transcript }
