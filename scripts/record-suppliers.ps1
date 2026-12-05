# SPDX-License-Identifier: GPL-2.0-or-later
param([Parameter(Mandatory)][string]$WorkDir, [Parameter(Mandatory)][string]$CrtDirectory)
. "$PSScriptRoot/common.ps1"
$records = @()
foreach ($file in Get-ChildItem "$WorkDir/payload" -File -Filter '*.dll') {
    $kind = $null
    $origin = $null
    if ($file.Name -match '^(msvcp140.*|vcruntime140.*|concrt140|vccorlib140)\.dll$') {
        $kind = 'Microsoft Visual C++ Runtime'
        $origin = Join-Path $CrtDirectory $file.Name
    } elseif ($file.Name -in @('dxcompiler.dll','dxil.dll')) {
        $kind = 'Microsoft DirectX Shader Compiler'
        $matches = @(Get-ChildItem "$env:WindowsSdkDir/Redist/D3D/arm64" -File -Filter "$($file.BaseName)*.dll")
        if ($matches.Count -ne 1) { throw 'Cannot uniquely identify the Microsoft ARM64 shader compiler source.' }
        $origin = $matches[0].FullName
    }
    if (!$kind) { continue }
    $signature = Get-AuthenticodeSignature $file.FullName
    if ($signature.Status -ne 'Valid' -or $signature.SignerCertificate.Subject -notmatch 'O=Microsoft Corporation(?:,|$)' -or
        !(Test-Path $origin) -or (Get-FileHash $origin).Hash -cne (Get-FileHash $file.FullName).Hash) {
        throw "Supplier signature or installed-toolchain correspondence failed: $($file.Name)"
    }
    $records += @{ path = $file.Name; component = $kind; origin = $origin
        version = $file.VersionInfo.ProductVersion; fileVersion = $file.VersionInfo.FileVersion
        copyright = $file.VersionInfo.LegalCopyright
        sha256 = (Get-FileHash $file.FullName -Algorithm SHA256).Hash.ToLowerInvariant()
        signer = $signature.SignerCertificate.Subject; signatureStatus = $signature.Status.ToString()
        certificateThumbprint = $signature.SignerCertificate.Thumbprint }
}
if ($records.Count -lt 1) { throw 'No Microsoft runtime supplier records found.' }
$records | ConvertTo-Json -Depth 5 | Set-Content "$WorkDir/logs/microsoft-suppliers.json"
$notice = @(
    'Microsoft runtime and shader compiler notices',
    'These signed components come from the installed Visual Studio/Windows SDK ARM64 redistribution directories.',
    'They remain proprietary Microsoft components. This project grants no additional rights.',
    'Visual Studio redistribution terms: https://visualstudio.microsoft.com/license-terms/',
    'Windows SDK terms: https://developer.microsoft.com/windows/downloads/windows-sdk/',
    'Review the applicable installed SDK/Visual Studio redistribution terms before public distribution.',
    ''
)
foreach ($record in $records) { $notice += "$($record.path): $($record.copyright) [$($record.version)]" }
New-Item -ItemType Directory -Force "$WorkDir/payload/licenses" | Out-Null
$notice | Set-Content "$WorkDir/payload/licenses/Microsoft-NOTICES.txt"
