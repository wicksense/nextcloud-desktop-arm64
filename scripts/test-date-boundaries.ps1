# SPDX-License-Identifier: GPL-2.0-or-later
[CmdletBinding()]
param([Parameter(Mandatory)][string]$WorkDir, [Parameter(Mandatory)][string]$CacheDir)
. "$PSScriptRoot/common.ps1"
$WorkDir = [IO.Path]::GetFullPath($WorkDir)
New-Item -ItemType Directory -Force "$WorkDir/logs" | Out-Null
Start-Transcript "$WorkDir/logs/date-boundary-probe.log"
$originalZone = Get-TimeZone
try {
    Enter-NativeToolchain
    & "$PSScriptRoot/fetch-upstream.ps1" -WorkDir $WorkDir
    . "$PSScriptRoot/dependencies.ps1"
    Install-Dependencies -WorkDir $WorkDir -CacheDir $CacheDir -Phase base -RequireCache
    $env:PATH = "$WorkDir/deps/arm64-native/bin;$env:PATH"
    Invoke-Checked cmake @('-S',"$script:ProjectRoot/tools/datefield-probe",'-B',"$WorkDir/date-probe",'-G','Ninja',
        '-DCMAKE_BUILD_TYPE=Release',"-DCMAKE_TOOLCHAIN_FILE=$WorkDir/vcpkg/scripts/buildsystems/vcpkg.cmake",
        '-DVCPKG_MANIFEST_MODE=OFF','-DVCPKG_TARGET_TRIPLET=arm64-native',"-DVCPKG_INSTALLED_DIR=$WorkDir/deps",
        "-DNEXTCLOUD_SOURCE=$WorkDir/desktop")
    $results = @()
    foreach ($phase in @('official','patched')) {
        if ($phase -eq 'patched') { & "$PSScriptRoot/apply-patches.ps1" -SourceDir "$WorkDir/desktop" }
        Invoke-Checked cmake @('--build',"$WorkDir/date-probe",'--parallel',$env:CMAKE_BUILD_PARALLEL_LEVEL)
        foreach ($zone in @('UTC','Pacific Standard Time','Tokyo Standard Time')) {
            Set-TimeZone -Id $zone
            & "$WorkDir/date-probe/date-boundary-probe.exe"
            $exitCode = $LASTEXITCODE
            $expected = if ($phase -eq 'official' -and $zone -eq 'Pacific Standard Time') { 42 } else { 0 }
            $results += @{ source = $phase; zone = $zone; exitCode = $exitCode; expectedExitCode = $expected }
            $results | ConvertTo-Json | Set-Content "$WorkDir/logs/date-boundary-results.json"
            if ($exitCode -ne $expected) { throw "Date boundary probe: $phase in $zone returned $exitCode; expected $expected." }
        }
    }
} finally {
    Set-TimeZone -Id $originalZone.Id
    Stop-Transcript
}
