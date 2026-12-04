# SPDX-License-Identifier: GPL-2.0-or-later
[CmdletBinding()]
param(
    [Parameter(Mandatory)][string]$WorkDir,
    [Parameter(Mandatory)][string]$CacheDir,
    [ValidateSet('base','qml','full')][string]$Phase = 'full',
    [switch]$RequireCache
)
. "$PSScriptRoot/common.ps1"
. "$PSScriptRoot/dependencies.ps1"
$WorkDir = [IO.Path]::GetFullPath($WorkDir)
if ($WorkDir.Length -gt 30) { throw 'Use a short physical work path (at most 30 characters).' }
New-Item -ItemType Directory -Force "$WorkDir/logs" | Out-Null
Start-Transcript "$WorkDir/logs/build.log"
try {
    Enter-NativeToolchain
    Install-Dependencies -WorkDir $WorkDir -CacheDir $CacheDir -Phase $Phase -RequireCache:$RequireCache
} finally { Stop-Transcript }
