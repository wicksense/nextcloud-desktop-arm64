# SPDX-License-Identifier: GPL-2.0-or-later
[CmdletBinding()]
param([Parameter(Mandatory)][string]$WorkDir,
      [Parameter(Mandatory)][ValidateSet('InstallToStage','UpstreamTests','Package','Verify','Evidence')][string]$Stage,
      [switch]$ReuseToolchain)
. "$PSScriptRoot/common.ps1"
$WorkDir = [IO.Path]::GetFullPath($WorkDir)
# Stages share a process in All. Keep every stage's environment changes local,
# including vcvarsall in standalone execution and Qt's isolated smoke test.
$savedEnvironment = [Environment]::GetEnvironmentVariables('Process')
function Write-StageEnvironmentMetrics([string]$Point) {
    $lengths = @{}
    foreach ($name in @('PATH','INCLUDE','LIB','LIBPATH')) {
        $value = [Environment]::GetEnvironmentVariable($name, 'Process')
        $lengths[$name] = @{ characters = ([string]$value).Length
            entries = @(([string]$value -split ';') | Where-Object { $_ }).Count }
    }
    # Record sizes only: never serialize environment values or unrelated keys.
    @{ stage = $Stage; point = $Point; reuseToolchain = [bool]$ReuseToolchain; variables = $lengths } |
        ConvertTo-Json -Depth 4 -Compress | Add-Content "$WorkDir/logs/stage-environment.jsonl"
}
Start-Transcript "$WorkDir/logs/$Stage.log"
try {
    Write-StageEnvironmentMetrics 'entry'
    if ($ReuseToolchain) {
        # All initializes vcvarsall once. Identity verification below is still
        # mandatory, including real compiler hashes on every stage entry.
        if (!$IsWindows -or [Runtime.InteropServices.RuntimeInformation]::OSArchitecture -ne 'Arm64' -or
            [Runtime.InteropServices.RuntimeInformation]::ProcessArchitecture -ne 'Arm64' -or
            $env:VSCMD_ARG_TGT_ARCH -ne 'arm64') {
            throw 'Reused toolchain requires native ARM64 PowerShell and an ARM64 MSVC target.'
        }
    } else { Enter-NativeToolchain }
    Write-StageEnvironmentMetrics 'toolchain-ready'
    $checkpoint = Get-Content "$WorkDir/logs/compiled-checkpoint.json" -Raw | ConvertFrom-Json
    if ($checkpoint.workPath -ine $WorkDir -or
        $checkpoint.compilationInputsHash -cne (Get-CompilationInputHash -SourceCommit $checkpoint.upstreamCommit) -or
        $checkpoint.patchesSha256 -cne (Get-FileHash "$script:ProjectRoot/patches/manifest.json").Hash -or
        $checkpoint.vcToolsVersion -cne $env:VCToolsVersion -or
        $checkpoint.windowsSdkVersion -cne $env:WindowsSDKVersion -or
        $checkpoint.imageVersion -cne $env:ImageVersion) {
        throw 'Compiled checkpoint compilation inputs, paths or toolchain differ; do not reuse it on this runner.'
    }
    if ((Get-FileHash "$WorkDir/logs/toolchain-identity.json" -Algorithm SHA256).Hash.ToLowerInvariant() -cne $checkpoint.toolchainIdentitySha256 -or
        ($checkpoint.dependencyRestoreSha256 -and
         (Get-FileHash "$WorkDir/logs/cache-restore.json" -Algorithm SHA256).Hash.ToLowerInvariant() -cne $checkpoint.dependencyRestoreSha256)) {
        throw 'Checkpoint dependency or toolchain evidence changed.'
    }
    Get-ToolchainIdentity | ConvertTo-Json -Depth 6 | Set-Content "$WorkDir/logs/current-toolchain-identity.json"
    Invoke-Checked python @("$PSScriptRoot/stage-provenance.py",'--compare-toolchains',"$WorkDir/logs/toolchain-identity.json","$WorkDir/logs/current-toolchain-identity.json")
    $prefix = "$WorkDir/deps/arm64-native"
    $pathEntries = [Collections.Generic.HashSet[string]]::new([StringComparer]::OrdinalIgnoreCase)
    $prepend = @("$prefix/bin", "$prefix/tools/Qt6/bin")
    if ($Stage -eq 'UpstreamTests') { $prepend = @("$WorkDir/client-build/bin") + $prepend }
    # Preserve first-match search order; Windows treats slash/case variants and
    # trailing separators as the same directory. Do not expand arbitrary values.
    $env:PATH = (($prepend + @($env:PATH -split ';')) | Where-Object {
        $_ -and $pathEntries.Add($_.Replace('/', '\').TrimEnd('\'))
    }) -join ';'
    $env:QT_PLUGIN_PATH = "$prefix/Qt6/plugins"
    $env:QML_IMPORT_PATH = "$prefix/Qt6/qml"
    $env:QML2_IMPORT_PATH = $env:QML_IMPORT_PATH
    $env:QT_FORCE_STDERR_LOGGING = '1'
    Write-StageEnvironmentMetrics 'stage-ready'
    switch ($Stage) {
        'InstallToStage' { Invoke-Checked cmake @('--install',"$WorkDir/client-build") }
        'UpstreamTests' {
            try {
                Invoke-Checked ctest @('--test-dir',"$WorkDir/client-build",'--output-on-failure','--timeout','300',
                    '--no-tests=error','--test-output-size-passed','10485760','--test-output-size-failed','10485760',
                    '--output-log',"$WorkDir/logs/ctest-complete.log",'--output-junit',"$WorkDir/logs/ctest.xml")
            } catch {
                $ctestFailure = $_
                $failedTests = "$WorkDir/client-build/Testing/Temporary/LastTestsFailed.log"
                if (Test-Path $failedTests) {
                    foreach ($line in Get-Content $failedTests) {
                        if ($line -match '^\d+:([A-Za-z][A-Za-z0-9_]*Test)$') {
                            $name = $Matches[1]
                            if (Test-Path "$WorkDir/client-build/bin/$name.exe") {
                                try { & "$PSScriptRoot/diagnose-test.ps1" -WorkDir $WorkDir -TestName $name }
                                catch { Write-Warning "Additional diagnostic result: $($_.Exception.Message)" }
                            }
                        }
                    }
                }
                # A diagnostic rerun never overrides the original failed test gate.
                throw $ctestFailure
            }
            [xml]$report = Get-Content "$WorkDir/logs/ctest.xml" -Raw
            if ([int]$report.testsuite.tests -lt 1 -or [int]$report.testsuite.failures -ne 0) {
                throw 'Upstream test report is empty or contains failures.'
            }
            @{ result = 'passed'; tests = [int]$report.testsuite.tests } | ConvertTo-Json |
                Set-Content "$WorkDir/logs/upstream-tests-passed.json"
        }
        'Package' { & "$PSScriptRoot/package.ps1" -WorkDir $WorkDir }
        'Verify' { & "$PSScriptRoot/verify-build.ps1" -WorkDir $WorkDir }
        'Evidence' {
            $tests = Get-Content "$WorkDir/logs/upstream-tests-passed.json" -Raw | ConvertFrom-Json
            if ($tests.result -cne 'passed' -or $tests.tests -lt 1) { throw 'Upstream test gate has not passed.' }
            Copy-Item "$WorkDir/logs/toolchain-info.json" "$WorkDir/output/toolchain-info.json"
            Copy-Item "$WorkDir/logs/ctest.xml" "$WorkDir/output/ctest.xml"
            Invoke-Checked python @("$PSScriptRoot/make-evidence.py",$WorkDir,$script:ProjectRoot)
        }
    }
} finally {
    # Restore on success AND failure; standalone calls must not leave vcvarsall
    # variables behind for the next invocation. Values remain in memory only.
    foreach ($key in @([Environment]::GetEnvironmentVariables('Process').Keys)) {
        if (!$savedEnvironment.Contains($key)) { Remove-Item -LiteralPath "Env:$key" -ErrorAction SilentlyContinue }
    }
    foreach ($key in $savedEnvironment.Keys) {
        [Environment]::SetEnvironmentVariable($key, $savedEnvironment[$key], 'Process')
    }
    try { Write-StageEnvironmentMetrics 'restored' } finally { Stop-Transcript }
}
