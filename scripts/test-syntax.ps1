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
Write-Host 'PowerShell parsed; MSI inspection helper compiled. Windows execution is still required.'
