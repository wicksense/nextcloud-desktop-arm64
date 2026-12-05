# SPDX-License-Identifier: GPL-2.0-or-later
param([Parameter(Mandatory)][string]$WorkDir)
. "$PSScriptRoot/common.ps1"
$schemaPath = "$WorkDir/logs/sbom-offline.schema.json"
Invoke-Checked python @("$PSScriptRoot/build_inventory.py",$script:ProjectRoot,$schemaPath)
$schema = Get-Content $schemaPath -Raw
$sbom = Get-Content "$WorkDir/output/sbom.cdx.json" -Raw
if (!(Test-Json -Json $sbom -Schema $schema -ErrorAction Stop)) { throw 'CycloneDX schema validation failed.' }
$ownership = @(Get-Content "$WorkDir/output/runtime-ownership.json" -Raw | ConvertFrom-Json)
$audit = @(Get-Content "$WorkDir/output/pe-audit.json" -Raw | ConvertFrom-Json)
if (@($ownership | Where-Object pe).Count -ne $audit.Count) { throw 'SBOM runtime coverage does not match the PE audit.' }
foreach ($image in $audit) {
    $owners = @($ownership | Where-Object { $_.path -ceq $image.path -and $_.sha256 -ceq $image.sha256 })
    if ($owners.Count -ne 1 -or $owners[0].components.Count -lt 1) { throw 'Runtime SBOM has an unowned or mismatched image.' }
}
@{ schema = 'CycloneDX 1.6'; schemaValidation = 'passed'; runtimeCoverage = 'passed'
   payloadFiles = $ownership.Count; runtimeImages = $audit.Count } | ConvertTo-Json |
    Set-Content "$WorkDir/output/sbom-validation.json"
