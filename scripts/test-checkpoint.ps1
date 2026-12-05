# SPDX-License-Identifier: GPL-2.0-or-later
[CmdletBinding()]
param([Parameter(Mandatory)][string]$WorkDir, [Parameter(Mandatory)][string]$CacheDir)
. "$PSScriptRoot/common.ps1"
$WorkDir = [IO.Path]::GetFullPath($WorkDir)
$logs = "$WorkDir/logs"
New-Item -ItemType Directory -Force $logs | Out-Null
if (!$IsWindows -or [Runtime.InteropServices.RuntimeInformation]::ProcessArchitecture -ne 'Arm64') {
    throw 'The checkpoint diagnostic requires native Windows ARM64 PowerShell.'
}
$started = Get-Date
$tar = (Get-Command tar -CommandType Application | Select-Object -First 1).Source
if ($tar -isnot [string]) { throw 'Tar selection must resolve one executable path.' }
$report = @{ classification = 'archive diagnostic fixture; never a compiled application checkpoint'
    tarCandidates = @(Get-Command tar -All | Select-Object Name, CommandType, Source)
    tarSha256 = (Get-FileHash $tar -Algorithm SHA256).Hash
    tarVersionInfo = (Get-Item $tar).VersionInfo | Select-Object FileVersion, ProductVersion
    volumesBefore = @(Get-CimInstance Win32_LogicalDisk | Select-Object DeviceID, FreeSpace, Size)
    results = @() }
function Invoke-ArchiveProbe([string]$Name, [string[]]$ArgumentList) {
    $start = [Diagnostics.ProcessStartInfo]::new($tar)
    $start.UseShellExecute = $false
    $start.RedirectStandardOutput = $true
    $start.RedirectStandardError = $true
    foreach ($argument in $ArgumentList) { $start.ArgumentList.Add($argument) }
    $process = [Diagnostics.Process]::Start($start)
    $stdout = $process.StandardOutput.ReadToEndAsync()
    $stderr = $process.StandardError.ReadToEndAsync()
    $process.WaitForExit()
    $stdout.Result | Set-Content "$logs/$Name.stdout.txt"
    $stderr.Result | Set-Content "$logs/$Name.stderr.txt"
    $result = @{ name=$Name; executable=$tar; arguments=$ArgumentList
        exitCode=$process.ExitCode; exitHex=$process.ExitCode.ToString('X8') }
    $process.Dispose()
    $report.results += $result
    $result | ConvertTo-Json -Depth 5 | Write-Host
    Write-Host $stdout.Result
    Write-Host $stderr.Result
    return $result.exitCode
}
try {
    $null = Invoke-ArchiveProbe 'tar-version' @('--version')
    $sample = Join-Path (Split-Path $WorkDir -Parent) 'archive probe sample'
    New-Item -ItemType Directory -Force "$sample/nested" | Out-Null
    'Small native tar fixture.' | Set-Content "$sample/nested/plain.txt"
    'Unicode path fixture.' | Set-Content "$sample/nested/日本語-é.txt"
    (Get-Item "$sample/nested/plain.txt").IsReadOnly = $true
    $smallArchive = Join-Path (Split-Path $WorkDir -Parent) 'probe-small.tar.gz'
    $smallExit = Invoke-ArchiveProbe 'tar-small' @('-czf',$smallArchive,'-C',$sample,'.')
    $report.smallArchiveBytes = if (Test-Path $smallArchive) { (Get-Item $smallArchive).Length } else { 0 }
    $plainSample = Join-Path (Split-Path $WorkDir -Parent) 'checkpoint-ascii'
    New-Item -ItemType Directory -Force $plainSample | Out-Null
    'ASCII writable fixture.' | Set-Content "$plainSample/plain.txt"
    $null = Invoke-ArchiveProbe 'tar-ascii-gzip' @('-czf',"$plainSample.tar.gz",'-C',$plainSample,'.')
    $null = Invoke-ArchiveProbe 'tar-ascii-uncompressed' @('-cf',"$plainSample.tar",'-C',$plainSample,'.')
    # The known old backend failure is explicitly retained as diagnostic data;
    # only the replacement production backend determines the round-trip gate.
    if (@($report.results | Where-Object { $_.exitCode -notin @(0,-1073741819) }).Count) {
        throw 'Unexpected native tar failure; inspect its captured stderr before proceeding.'
    }
    if ($smallExit -ne 0) { Write-Warning 'Reproduced Windows bsdtar access violation; testing the Python checkpoint backend.' }
    Invoke-Checked python @("$PSScriptRoot/dependency-cache.py",'restore','--work',$WorkDir,'--cache',$CacheDir)
    Remove-Item Env:GH_TOKEN -ErrorAction SilentlyContinue
    # Real cache-only installation supplies the same dependency/source layout,
    # junctions and long paths as compilation; no application target is built.
    Enter-NativeToolchain
    Get-ToolchainIdentity | ConvertTo-Json -Depth 6 | Set-Content "$logs/toolchain-identity.json"
    . "$PSScriptRoot/dependencies.ps1"
    Install-Dependencies -WorkDir $WorkDir -CacheDir $CacheDir -RequireCache
    & "$PSScriptRoot/fetch-upstream.ps1" -WorkDir $WorkDir
    & "$PSScriptRoot/apply-patches.ps1" -SourceDir "$WorkDir/desktop"
    $files = @(Get-ChildItem $WorkDir -File -Force -Recurse)
    $report.workspace = @{ files=$files.Count; bytes=($files | Measure-Object Length -Sum).Sum
        longestPaths=@($files | Sort-Object { $_.FullName.Length } -Descending | Select-Object -First 10 FullName, Length)
        reparsePoints=@(Get-ChildItem $WorkDir -Force -Recurse -Attributes ReparsePoint | Select-Object FullName, LinkType, Target)
        rootAcl=(Get-Acl $WorkDir).AccessToString }
    Invoke-Checked python @("$script:ProjectRoot/tests/checkpoint_roundtrip.py",$WorkDir)
    Invoke-Checked python @("$PSScriptRoot/stage-provenance.py",'--check-toolchain',$WorkDir)
    $env:PATH = "$WorkDir/deps/arm64-native/bin;$env:PATH"
    $qtpaths = (Get-ChildItem "$WorkDir/deps/arm64-native/tools/Qt6/bin" -Filter 'qtpaths*.exe' | Select-Object -First 1).FullName
    $version = & $qtpaths --qt-version
    if ($LASTEXITCODE -ne 0 -or $version.Trim() -cne (Read-Lock).qt.version) { throw 'Restored Qt runtime/version check failed.' }
    $report.restoredQtVersion = $version.Trim()
} finally {
    $report.volumesAfter = @(Get-CimInstance Win32_LogicalDisk | Select-Object DeviceID, FreeSpace, Size)
    $report.applicationEvents = @(Get-WinEvent -FilterHashtable @{LogName='Application'; StartTime=$started} -ErrorAction SilentlyContinue |
        Where-Object Id -in @(1000,1001) | Select-Object TimeCreated, Id, Message)
    $report | ConvertTo-Json -Depth 12 | Set-Content "$logs/checkpoint-native-probe.json"
}
