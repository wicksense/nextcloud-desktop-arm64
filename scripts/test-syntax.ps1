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
Write-Host 'PowerShell parsed; MSI inspection helper compiled. Windows execution is still required.'
