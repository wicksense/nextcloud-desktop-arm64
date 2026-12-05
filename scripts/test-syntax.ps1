# SPDX-License-Identifier: GPL-2.0-or-later
$ErrorActionPreference = 'Stop'
$failed = $false
foreach ($file in Get-ChildItem $PSScriptRoot -Filter '*.ps1') {
    $errors = $null
    $tokens = $null
    $null = [Management.Automation.Language.Parser]::ParseFile($file.FullName, [ref]$tokens, [ref]$errors)
    if ($errors) { $failed = $true; $errors | Format-List }
}
Add-Type -Path "$PSScriptRoot/MsiInspection.cs"
if ($failed) { throw 'PowerShell syntax validation failed.' }
# Exercise the real selectors without network, vcpkg or native compilation.
$script:ProjectRoot = Split-Path $PSScriptRoot -Parent
. "$PSScriptRoot/dependencies.ps1"
$phases = @{}
foreach ($phase in @('base','icons','qml','remainder','full')) {
    $phases[$phase] = Get-DependencyManifest -Phase $phase
}
function Get-RootNames($Manifest) {
    return @($Manifest.dependencies | ForEach-Object { if ($_ -is [string]) { $_ } else { $_.name } })
}
$all = @(Get-RootNames $phases.full | Sort-Object -Unique)
$qml = @(Get-RootNames $phases.qml)
$remainder = @(Get-RootNames $phases.remainder)
$cached = @(Get-RootNames $phases.icons)
$union = @(@($qml + $remainder) | Sort-Object -Unique)
if (Compare-Object $all $union) { throw 'Parallel phases lose or introduce dependency roots.' }
if (@($qml | Where-Object { $_ -in $remainder -and $_ -notin $cached }).Count) {
    throw 'Parallel phases would compile the same new root twice.'
}
if ('qt5compat' -notin $qml -or 'qttools' -notin $remainder -or 'qttranslations' -notin $remainder) {
    throw 'QML-dependent Qt5Compat and independent translation/tool roots are misassigned.'
}
$base = $phases.full.dependencies | Where-Object { $_ -isnot [string] -and $_.name -eq 'qtbase' }
foreach ($phase in $phases.Keys) {
    $selected = $phases[$phase].dependencies | Where-Object { $_ -isnot [string] -and $_.name -eq 'qtbase' }
    if (($selected | ConvertTo-Json -Depth 20 -Compress) -cne ($base | ConvertTo-Json -Depth 20 -Compress)) {
        throw "Qt Base features changed in $phase; this could invalidate its verified ABI."
    }
    foreach ($dependency in $phases[$phase].dependencies) {
        $name = if ($dependency -is [string]) { $dependency } else { $dependency.name }
        $original = $phases.full.dependencies | Where-Object {
            $originalName = if ($_ -is [string]) { $_ } else { $_.name }
            $originalName -eq $name
        }
        if (($dependency | ConvertTo-Json -Depth 20 -Compress) -cne ($original | ConvertTo-Json -Depth 20 -Compress)) {
            throw "Dependency features/defaults changed for $name in $phase."
        }
    }
}
Write-Host 'Dependency phase partition preserves all roots/features and the Qt Base ABI inputs.'
# Exercise the actual script and actual manifest paths/hashes in an isolated
# fixture. Application is tested separately against pinned upstream source; here
# validation-only targets keep filename tests independent of that source checkout.
$patchFixture = Join-Path ([IO.Path]::GetTempPath()) ('nc-patch-validation-' + [Guid]::NewGuid().ToString('N'))
try {
    New-Item -ItemType Directory -Force "$patchFixture/scripts", "$patchFixture/source" | Out-Null
    Copy-Item "$PSScriptRoot/apply-patches.ps1", "$PSScriptRoot/common.ps1" "$patchFixture/scripts/"
    & git -C "$patchFixture/source" init --quiet
    if ($LASTEXITCODE -ne 0) { throw 'Cannot initialize patch validation fixture.' }
    $actualManifest = Get-Content "$script:ProjectRoot/patches/manifest.json" -Raw | ConvertFrom-Json
    foreach ($patch in $actualManifest.patches) {
        $destination = Join-Path $patchFixture $patch.path
        New-Item -ItemType Directory -Force (Split-Path $destination -Parent) | Out-Null
        Copy-Item (Join-Path $script:ProjectRoot $patch.path) $destination
        $patch.target = 'validation-only'
    }
    $actualManifest | ConvertTo-Json -Depth 10 | Set-Content "$patchFixture/patches/manifest.json"
    & "$patchFixture/scripts/apply-patches.ps1" -SourceDir "$patchFixture/source"
    $rejected = @(
        '../patches/dependencies/CVE-2026-116337-qtbase-6.11-0001.patch',
        '/patches/dependencies/CVE-2026-116337-qtbase-6.11-0001.patch',
        'C:/patches/dependencies/CVE-2026-116337-qtbase-6.11-0001.patch',
        'patches/dependencies/../CVE-2026-116337-qtbase-6.11-0001.patch',
        'patches/dependencies/CVE-2026-116337-qtbase-6.11/0001.patch',
        'patches/dependencies/CVE-2026-116337-qtbase-6..11-0001.patch',
        'patches/dependencies/CVE-2026-116337-qtbase-6.11-0001.patch:stream',
        'patches\dependencies\CVE-2026-116337-qtbase-6.11-0001.patch',
        'patches/nextcloud/CVE-2026-116337-qtbase-6.11-0001.patch',
        'patches/dependencies/cve-2026-116337-qtbase-6.11-0001.patch',
        'patches/dependencies/CVE-2026-116337-Qtbase-6.11-0001.patch',
        'patches/dependencies/CVE-2026-116337-qtbase-6.11-001.patch',
        'patches/nextcloud/0001-Uppercase.patch',
        "patches/dependencies/CVE-2026-116337-qtbase-6.11-0001.patch`n"
    )
    foreach ($name in $rejected) {
        @{ patches = @(@{path=$name; target='validation-only'; sha256=('0' * 64)}) } |
            ConvertTo-Json -Depth 10 | Set-Content "$patchFixture/patches/manifest.json"
        $failure = $null
        try { & "$patchFixture/scripts/apply-patches.ps1" -SourceDir "$patchFixture/source" }
        catch { $failure = $_.Exception.Message }
        if ($failure -cne 'Invalid patch path.') { throw "Unsafe patch path was not rejected: $name ($failure)" }
    }
    foreach ($patch in $actualManifest.patches) {
        # Every accepted actual filename must still require its exact SHA-256.
        @{ patches = @(@{path=$patch.path; target='validation-only'; sha256=('0' * 64)}) } |
            ConvertTo-Json -Depth 10 | Set-Content "$patchFixture/patches/manifest.json"
        $failure = $null
        try { & "$patchFixture/scripts/apply-patches.ps1" -SourceDir "$patchFixture/source" }
        catch { $failure = $_.Exception.Message }
        if ($failure -notlike 'Patch checksum mismatch: *') { throw "Patch hash was not enforced: $($patch.path) ($failure)" }
    }
    Write-Host "Actual patch script accepted all $($actualManifest.patches.Count) manifest paths/hashes, rejected $($rejected.Count) unsafe names and rejected every altered hash."
}
finally {
    Remove-Item -LiteralPath $patchFixture -Recurse -Force -ErrorAction SilentlyContinue
}
Write-Host 'PowerShell parsed; MSI inspection helper compiled. Windows execution is still required.'
