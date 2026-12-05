# SPDX-License-Identifier: GPL-2.0-or-later
[CmdletBinding()]
param(
    [Parameter(Mandatory)][string]$WorkDir,
    [Parameter(Mandatory)][string]$CacheDir,
    [ValidateSet('foundation','base','icons','qml','remainder','full')][string]$Phase = 'full',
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
    Get-ToolchainIdentity | ConvertTo-Json -Depth 6 | Set-Content "$WorkDir/logs/toolchain-identity.json"
    Install-Dependencies -WorkDir $WorkDir -CacheDir $CacheDir -Phase $Phase -RequireCache:$RequireCache
    . "$PSScriptRoot/test-qt-configuration.ps1"
    if ($Phase -eq 'foundation') {
        $prefix = "$WorkDir/deps/arm64-native"
        $env:PATH = "$prefix/bin;$env:PATH"
        Invoke-Checked python @("$PSScriptRoot/pe_audit.py","$prefix/bin",'--system-dir',"$env:SystemRoot/System32",
            '--require-mitigations','--output',"$WorkDir/logs/foundation-pe-audit.json")
        Invoke-Checked cmake @('-S',"$script:ProjectRoot/tools/foundation-probe",'-B',"$WorkDir/foundation-probe",'-G','Ninja',
            '-DCMAKE_BUILD_TYPE=Release',"-DCMAKE_TOOLCHAIN_FILE=$WorkDir/vcpkg/scripts/buildsystems/vcpkg.cmake",
            '-DVCPKG_MANIFEST_MODE=OFF','-DVCPKG_TARGET_TRIPLET=arm64-native',"-DVCPKG_INSTALLED_DIR=$WorkDir/deps")
        Invoke-Checked cmake @('--build',"$WorkDir/foundation-probe",'--parallel',$env:CMAKE_BUILD_PARALLEL_LEVEL)
        Invoke-Checked "$WorkDir/foundation-probe/foundation-probe.exe" @()
    } else { Test-QtConfiguration -WorkDir $WorkDir }
    if ($Phase -eq 'icons') {
        $prefix = "$WorkDir/deps/arm64-native"
        $env:PATH = "$prefix/bin;$prefix/tools/Qt6/bin;$env:PATH"
        $env:QT_PLUGIN_PATH = "$prefix/Qt6/plugins"
        Invoke-Checked cmake @('-S',"$script:ProjectRoot/tools/icon-tools",'-B',"$WorkDir/icon-tools",'-G','Ninja',
            '-DCMAKE_BUILD_TYPE=Release',"-DCMAKE_TOOLCHAIN_FILE=$WorkDir/vcpkg/scripts/buildsystems/vcpkg.cmake",
            '-DVCPKG_MANIFEST_MODE=OFF','-DVCPKG_TARGET_TRIPLET=arm64-native',"-DVCPKG_INSTALLED_DIR=$WorkDir/deps")
        Invoke-Checked cmake @('--build',"$WorkDir/icon-tools",'--parallel',$env:CMAKE_BUILD_PARALLEL_LEVEL)
        . "$PSScriptRoot/test-icon-renderer.ps1"
        Test-IconRenderer -WorkDir $WorkDir -SvgPath "$script:ProjectRoot/tools/icon-tools/test.svg"
    }
} finally { Stop-Transcript }
