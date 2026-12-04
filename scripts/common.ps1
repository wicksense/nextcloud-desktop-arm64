# SPDX-License-Identifier: GPL-2.0-or-later
Set-StrictMode -Version Latest
$ErrorActionPreference = 'Stop'
$script:ProjectRoot = Split-Path $PSScriptRoot -Parent

function Invoke-Checked {
    param([string]$File, [string[]]$Arguments)
    Write-Host "> $File $($Arguments -join ' ')"
    & $File @Arguments
    if ($LASTEXITCODE -ne 0) { throw "$File failed with exit code $LASTEXITCODE" }
}

function Read-Lock {
    $lock = Get-Content "$script:ProjectRoot/config/versions.json" -Raw | ConvertFrom-Json
    if ($lock.upstream.repository -cne 'https://github.com/nextcloud/desktop.git' -or
        $lock.vcpkg.repository -cne 'https://github.com/microsoft/vcpkg.git' -or
        $lock.upstream.commit -cnotmatch '^[a-f0-9]{40}$' -or
        $lock.vcpkg.commit -cnotmatch '^[a-f0-9]{40}$' -or $lock.policy.updater) {
        throw 'Invalid source lock or unsafe updater policy.'
    }
    return $lock
}

function Get-CompilationInputHash {
    param([ValidatePattern('^[a-f0-9]{40}$')][string]$SourceCommit)
    # Packaging/verifier/documentation fixes may reuse a reviewed checkpoint.
    # Changes to compiler setup, source, flags, patches or dependencies may not.
    $files = @('config/versions.json','config/vcpkg.json','config/arm64-native.cmake',
        'patches/manifest.json','scripts/build-arm64.ps1','scripts/common.ps1',
        'scripts/fetch-upstream.ps1','scripts/apply-patches.ps1','scripts/dependencies.ps1',
        'scripts/test-qt-configuration.ps1','scripts/test-icon-renderer.ps1')
    foreach ($folder in @('patches/nextcloud','patches/dependencies','tools/icon-tools','tools/qt-preflight')) {
        $files += Get-ChildItem "$script:ProjectRoot/$folder" -File -Recurse |
            Where-Object { $_.FullName -notmatch '__pycache__|\.pyc$' } |
            ForEach-Object { [IO.Path]::GetRelativePath($script:ProjectRoot,$_.FullName).Replace('\','/') }
    }
    $records = @($SourceCommit) + @($files | Sort-Object -Unique | ForEach-Object {
        "$_`:$((Get-FileHash "$script:ProjectRoot/$_" -Algorithm SHA256).Hash)"
    })
    return [Convert]::ToHexString([Security.Cryptography.SHA256]::HashData(
        [Text.Encoding]::UTF8.GetBytes(($records -join "`n")))).ToLowerInvariant()
}

function Assert-StandaloneInstallerRuntime {
    param([string]$AuditPath)
    # A serviced CI image may hide a dependency absent on a clean laptop.
    foreach ($image in (Get-Content $AuditPath -Raw | ConvertFrom-Json)) {
        foreach ($dependency in $image.imports) {
            if ($dependency -match '^(?:msvcp|msvcr|vcruntime|concrt|vccorlib)[0-9].*\.dll$') {
                throw "Installer custom action $($image.path) requires a preinstalled C++ redistributable: $dependency"
            }
        }
    }
}

function Get-VerifiedDownload {
    param([string]$Url, [string]$Sha256, [string]$Destination)
    if ($Url -cnotmatch '^https://' -or $Sha256 -cnotmatch '^[a-f0-9]{64}$') { throw 'Invalid download pin.' }
    if (!(Test-Path $Destination)) {
        New-Item -ItemType Directory -Force (Split-Path $Destination -Parent) | Out-Null
        Invoke-WebRequest -Uri $Url -OutFile "$Destination.partial" -MaximumRetryCount 3
        if ((Get-FileHash "$Destination.partial" -Algorithm SHA256).Hash.ToLowerInvariant() -cne $Sha256) {
            throw "Download checksum mismatch: $Url"
        }
        Move-Item "$Destination.partial" $Destination
    }
    if ((Get-FileHash $Destination -Algorithm SHA256).Hash.ToLowerInvariant() -cne $Sha256) {
        throw "Cached download checksum mismatch: $Destination"
    }
}

function Get-PinnedRepository {
    param([string]$Url, [string]$Commit, [string]$Destination)
    if ($Commit -cnotmatch '^[a-f0-9]{40}$' -or $Url -cnotmatch '^https://github.com/[A-Za-z0-9_.-]+/[A-Za-z0-9_.-]+\.git$') {
        throw 'Invalid repository pin.'
    }
    if (Test-Path $Destination) { throw "Use a clean work directory; already exists: $Destination" }
    Invoke-Checked git @('init', $Destination)
    Invoke-Checked git @('-C', $Destination, 'remote', 'add', 'origin', $Url)
    Invoke-Checked git @('-C', $Destination, 'fetch', '--no-tags', '--depth=1', 'origin', $Commit)
    Invoke-Checked git @('-C', $Destination, '-c', 'core.hooksPath=NUL', 'checkout', '--detach', $Commit)
    if ((& git -C $Destination rev-parse HEAD).Trim() -cne $Commit) { throw 'Git commit mismatch.' }
}

function Enter-NativeToolchain {
    if (!$IsWindows -or [Runtime.InteropServices.RuntimeInformation]::OSArchitecture -ne 'Arm64' -or
        [Runtime.InteropServices.RuntimeInformation]::ProcessArchitecture -ne 'Arm64') {
        throw 'Run in native ARM64 PowerShell on Windows ARM64.'
    }
    $vswhere = "${env:ProgramFiles(x86)}/Microsoft Visual Studio/Installer/vswhere.exe"
    $vs = & $vswhere -latest -products '*' -requires Microsoft.VisualStudio.Component.VC.Tools.ARM64 -property installationPath
    if ($LASTEXITCODE -ne 0 -or !$vs) { throw 'Install Visual Studio C++ ARM64 tools and Windows SDK.' }
    # Pass cmd.exe its raw command line: PowerShell's native argument quoting
    # otherwise adds another quote pair around the Visual Studio path.
    $start = [Diagnostics.ProcessStartInfo]::new($env:ComSpec)
    $start.Arguments = "/d /s /c `"`"$vs\VC\Auxiliary\Build\vcvarsall.bat`" arm64 >nul && set`""
    $start.UseShellExecute = $false
    $start.RedirectStandardOutput = $true
    $start.RedirectStandardError = $true
    $process = [Diagnostics.Process]::Start($start)
    $stdout = $process.StandardOutput.ReadToEndAsync()
    $stderr = $process.StandardError.ReadToEndAsync()
    $process.WaitForExit()
    if ($process.ExitCode -ne 0) { throw "vcvarsall arm64 failed: $($stderr.Result)" }
    $dump = $stdout.Result -split '\r?\n'
    $process.Dispose()
    foreach ($line in $dump) {
        if ($line -match '^([^=]+)=(.*)$') { [Environment]::SetEnvironmentVariable($Matches[1], $Matches[2], 'Process') }
    }
    if ($env:VSCMD_ARG_TGT_ARCH -ne 'arm64') { throw 'MSVC target must be arm64.' }
    # Prevent preinstalled x64 runtime packages from satisfying dependency lookups.
    $env:PATH = (($env:PATH -split ';') | Where-Object {
        $_ -and $_ -notmatch '(?i)Strawberry|OpenSSL|Inkscape|mingw|msys64|Git\\usr\\bin'
    }) -join ';'
    $env:VCPKG_DISABLE_METRICS = '1'
    $env:DOTNET_CLI_TELEMETRY_OPTOUT = '1'
    $env:VCPKG_BINARY_SOURCES = 'clear'
    $env:VCPKG_DEFAULT_TRIPLET = 'arm64-native'
    $env:VCPKG_DEFAULT_HOST_TRIPLET = 'arm64-native'
    $jobs = [Math]::Min(4, [Environment]::ProcessorCount)
    if ($env:NC_BUILD_JOBS) {
        if ($env:NC_BUILD_JOBS -notmatch '^[1-8]$') { throw 'NC_BUILD_JOBS must be 1 through 8.' }
        $jobs = [Math]::Min([int]$env:NC_BUILD_JOBS, [Environment]::ProcessorCount)
    }
    $env:VCPKG_MAX_CONCURRENCY = [string]$jobs
    $env:CMAKE_BUILD_PARALLEL_LEVEL = [string]$jobs
    $env:QT_QPA_PLATFORM = 'offscreen'
}
