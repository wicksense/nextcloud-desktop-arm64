# SPDX-License-Identifier: GPL-2.0-or-later
[CmdletBinding()]
param([Parameter(Mandatory)][string]$SourceDir)
. "$PSScriptRoot/common.ps1"
$manifest = Get-Content "$script:ProjectRoot/patches/manifest.json" -Raw | ConvertFrom-Json
# Keep numbered local patches and Qt's CVE-YYYY-ID-qtmodule-MAJOR.MINOR[-NNNN]
# convention. CVE names are dependency-only; neither form permits path segments.
$patchPathPattern = '\Apatches/(?:(?:nextcloud|dependencies)/[0-9]{4}-[a-z0-9-]+|dependencies/CVE-[0-9]{4}-[0-9]{4,}-qt[a-z0-9]+-[0-9]+\.[0-9]+(?:-[0-9]{4})?)\.patch\z'
foreach ($patch in $manifest.patches) {
    if ($patch.path -cnotmatch $patchPathPattern) { throw 'Invalid patch path.' }
    $path = Join-Path $script:ProjectRoot $patch.path
    if ((Get-FileHash $path -Algorithm SHA256).Hash.ToLowerInvariant() -cne $patch.sha256) { throw "Patch checksum mismatch: $path" }
    if ($patch.target -eq 'nextcloud') {
        Invoke-Checked git @('-C', $SourceDir, 'apply', '--check', '--whitespace=error-all', $path)
        Invoke-Checked git @('-C', $SourceDir, 'apply', '--whitespace=error-all', $path)
    }
}
# No fuzzy/three-way application, reverse-skip, optional patches or generated repairs.
Invoke-Checked git @('-C', $SourceDir, 'diff', '--check')
