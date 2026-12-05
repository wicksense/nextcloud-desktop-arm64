# SPDX-License-Identifier: GPL-2.0-or-later
[CmdletBinding()]
param([Parameter(Mandatory)][string]$WorkDir,
      [Parameter(Mandatory)][ValidateSet('InstallToStage','UpstreamTests','Package','Verify','Evidence')][string]$Stage)
. "$PSScriptRoot/common.ps1"
$WorkDir = [IO.Path]::GetFullPath($WorkDir)
Start-Transcript "$WorkDir/logs/$Stage.log"
try {
    Enter-NativeToolchain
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
    $env:PATH = "$prefix/bin;$prefix/tools/Qt6/bin;$env:PATH"
    $env:QT_PLUGIN_PATH = "$prefix/Qt6/plugins"
    $env:QML_IMPORT_PATH = "$prefix/Qt6/qml"
    $env:QML2_IMPORT_PATH = $env:QML_IMPORT_PATH
    $env:QT_FORCE_STDERR_LOGGING = '1'
    switch ($Stage) {
        'InstallToStage' { Invoke-Checked cmake @('--install',"$WorkDir/client-build") }
        'UpstreamTests' {
            $env:PATH = "$WorkDir/client-build/bin;$env:PATH"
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
} finally { Stop-Transcript }
