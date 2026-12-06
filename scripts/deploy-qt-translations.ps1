# SPDX-License-Identifier: GPL-2.0-or-later
[CmdletBinding()]
param([Parameter(Mandatory)][string]$WorkDir, [switch]$Verify)
Set-StrictMode -Version Latest
$ErrorActionPreference = 'Stop'
$source = "$WorkDir/deps/arm64-native/translations/Qt6"
$target = "$WorkDir/payload/translations"
$catalogs = @(Get-ChildItem -LiteralPath $source -File -Filter 'qtbase_*.qm')
if (!$catalogs.Count -or !($catalogs | Where-Object Name -ceq 'qtbase_de.qm')) {
    throw 'Verified Qt translation package is missing the required Qt Base catalogs.'
}
if (!$Verify) { New-Item -ItemType Directory -Force $target | Out-Null }
function Assert-QtCatalog([string]$Path) {
    # Qt's compiled-catalog magic, from QTranslator. This checks the container;
    # byte identity below binds deployed Base catalogs to the verified package.
    $magic = '3cb86418caef9c95cd211cbf60a1bddd'
    $stream = [IO.File]::OpenRead($Path)
    try {
        $header = [byte[]]::new(16)
        if ($stream.Read($header,0,16) -ne 16 -or
            [Convert]::ToHexString($header).ToLowerInvariant() -cne $magic) {
            throw 'Invalid compiled Qt translation catalog.'
        }
    } finally { $stream.Dispose() }
}
$records = @()
foreach ($catalog in $catalogs | Sort-Object Name) {
    Assert-QtCatalog $catalog.FullName
    $destination = Join-Path $target $catalog.Name
    if (!$Verify) { Copy-Item -LiteralPath $catalog.FullName -Destination $destination -Force }
    if (!(Test-Path -LiteralPath $destination) -or
        (Get-FileHash -LiteralPath $destination -Algorithm SHA256).Hash -cne
        (Get-FileHash -LiteralPath $catalog.FullName -Algorithm SHA256).Hash) {
        throw "Qt Base catalog missing or differs from verified dependency: $($catalog.Name)"
    }
    # Official windeployqt merges used-module catalogs into qt_<locale>.qm.
    # Keep those complete catalogs and require coverage for every Base locale.
    $mergedName = $catalog.Name.Replace('qtbase_', 'qt_')
    $merged = Join-Path $target $mergedName
    if (!(Test-Path -LiteralPath $merged)) { throw "Merged Qt translation catalog missing: $mergedName" }
    Assert-QtCatalog $merged
    $records += @{ source = "deps/arm64-native/translations/Qt6/$($catalog.Name)"
        path = "translations/$($catalog.Name)"
        sha256 = (Get-FileHash -LiteralPath $destination -Algorithm SHA256).Hash.ToLowerInvariant()
        mergedPath = "translations/$mergedName"
        mergedSha256 = (Get-FileHash -LiteralPath $merged -Algorithm SHA256).Hash.ToLowerInvariant() }
}
if ($Verify) {
    # Compare with the deployment receipt as well as current dependency bytes.
    $receipt = @(Get-Content "$WorkDir/logs/qt-translation-deployment.json" -Raw | ConvertFrom-Json)
    if ($receipt.Count -ne $records.Count) { throw 'Qt translation deployment receipt count mismatch.' }
    for ($i = 0; $i -lt $records.Count; $i++) {
        foreach ($key in @('source','path','sha256','mergedPath','mergedSha256')) {
            if ($receipt[$i].$key -cne $records[$i][$key]) { throw 'Qt translation deployment receipt mismatch.' }
        }
    }
    @{ result = 'passed'; baseCatalogs = $records.Count; mergedCatalogs = $records.Count
       source = 'verified vcpkg qttranslations'; byteIdentity = 'passed'; catalogContainers = 'passed' } |
        ConvertTo-Json | Set-Content "$WorkDir/output/qt-translations-verification.json"
} else {
    $records | ConvertTo-Json -Depth 4 -AsArray | Set-Content "$WorkDir/logs/qt-translation-deployment.json"
}
Write-Host "Qt translation catalogs: $($records.Count) Base + $($records.Count) merged; verified=$([bool]$Verify)."
