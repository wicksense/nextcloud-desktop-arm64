# SPDX-License-Identifier: GPL-2.0-or-later
[CmdletBinding()]
param([switch]$Native, [string]$WorkDir = "$PSScriptRoot/../.work/environment-probe")
. "$PSScriptRoot/common.ps1"
$productionRoot = $script:ProjectRoot
$WorkDir = [IO.Path]::GetFullPath($WorkDir)
New-Item -ItemType Directory -Force "$WorkDir/logs" | Out-Null
function Restore-ProbeEnvironment($Saved) {
    foreach ($key in @([Environment]::GetEnvironmentVariables('Process').Keys)) {
        if (!$Saved.Contains($key)) { Remove-Item -LiteralPath "Env:$key" -ErrorAction SilentlyContinue }
    }
    foreach ($key in $Saved.Keys) { [Environment]::SetEnvironmentVariable($key, $Saved[$key], 'Process') }
}
function Assert-ProbeEnvironment($Expected) {
    $actual = [Environment]::GetEnvironmentVariables('Process')
    if ($actual.Count -ne $Expected.Count) {
        throw 'Stage leaked or removed environment keys.'
    }
    foreach ($key in $Expected.Keys) {
        if (!$actual.Contains($key) -or $actual[$key] -cne $Expected[$key]) { throw 'Stage changed its caller environment.' }
    }
}
$tokens = $null; $errors = $null
$ast = [Management.Automation.Language.Parser]::ParseFile("$PSScriptRoot/run-build-stage.ps1", [ref]$tokens, [ref]$errors)
if ($errors) { throw 'Stage script syntax error.' }
$production = $ast.Extent.Text
$pathStart = $production.IndexOf('    $pathEntries = ')
$pathEnd = $production.IndexOf('    $env:QT_PLUGIN_PATH = ', $pathStart)
if ($pathStart -lt 0 -or $pathEnd -lt 0) { throw 'Cannot locate production PATH setup.' }
$pathBlock = [scriptblock]::Create($production.Substring($pathStart, $pathEnd - $pathStart))
$metrics = $ast.Find({ param($node) $node -is [Management.Automation.Language.FunctionDefinitionAst] -and
    $node.Name -eq 'Write-StageEnvironmentMetrics' }, $true)
. ([scriptblock]::Create($metrics.Extent.Text))
$outerTry = @($ast.EndBlock.Statements | Where-Object { $_ -is [Management.Automation.Language.TryStatementAst] })
if ($outerTry.Count -ne 1) { throw 'Expected one stage environment boundary.' }
$restoreText = ($outerTry[0].Finally.Statements | ForEach-Object { $_.Extent.Text }) -join "`n"
# Execute the actual restoration statements without a transcript in portable tests.
$restoreBlock = [scriptblock]::Create($restoreText)
$initial = [Environment]::GetEnvironmentVariables('Process')
try {
    & {
        $Stage = 'UpstreamTests'; $ReuseToolchain = $true
        $prefix = 'C:/nc/deps/arm64-native'; $WorkDir = 'C:/nc'
        $env:PATH = 'C:\WINDOWS\System32;c:\windows\system32\;C:/nc/deps/arm64-native/bin;C:\nc\deps\arm64-native\bin\;C:\Tools'
        . $pathBlock
        $once = $env:PATH
        . $pathBlock
        if ($env:PATH -cne $once -or ($env:PATH -split ';').Count -ne 5 -or
            !$env:PATH.StartsWith('C:/nc/client-build/bin;C:/nc/deps/arm64-native/bin;C:/nc/deps/arm64-native/tools/Qt6/bin;')) {
            throw 'PATH setup is not stable, unique or correctly ordered.'
        }
    }
    Restore-ProbeEnvironment $initial
    foreach ($fail in @($false,$true)) {
        & {
            $savedEnvironment = [Environment]::GetEnvironmentVariables('Process')
            # A private sentinel verifies values never enter metrics or diagnostics.
            $env:NC_STAGE_TEST_SECRET = [Guid]::NewGuid().ToString('N')
            $sentinel = $env:NC_STAGE_TEST_SECRET
            $Stage = 'Verify'; $ReuseToolchain = $true
            function Stop-Transcript { }
            $caught = $false
            try {
                $env:PATH = 'C:/fixture'; $env:INCLUDE = 'fixture'; $env:LIB = 'fixture'; $env:LIBPATH = 'fixture'
                $env:QT_QUICK_BACKEND = 'software'
                Remove-Item Env:QML_IMPORT_PATH -ErrorAction SilentlyContinue
                if ($fail) { throw 'expected fixture failure' }
            } catch {
                if ($_.Exception.Message -cne 'expected fixture failure') { throw }
                $caught = $true
            } finally { . $restoreBlock }
            if ($caught -ne $fail) { throw 'Fixture failure was not propagated.' }
            Assert-ProbeEnvironment $savedEnvironment
            $record = Get-Content "$WorkDir/logs/stage-environment.jsonl" -Tail 1
            if ($record.Contains($sentinel) -or $record.Contains('NC_STAGE_TEST_SECRET')) { throw 'Metrics exposed environment values.' }
        }
    }
    & {
        $guard = $ast.Find({ param($node)
            $node -is [Management.Automation.Language.AssignmentStatementAst] -and
            $node.Left.Extent.Text -eq '$identityMismatches'
        }, $true)
        if (!$guard) { throw 'Cannot locate the production compilation identity guard.' }
        $guardBlock = [scriptblock]::Create($guard.Extent.Text)
        function Get-CompilationInputHash { param($SourceCommit) return ('a' * 64) }
        function Get-FileHash { param($Path) return @{ Hash = ('B' * 64) } }
        $env:VCToolsVersion = 'fixture-vc'; $env:WindowsSDKVersion = 'fixture-sdk'; $env:ImageVersion = 'fixture-image'
        $WorkDir = 'D:\a\_temp\nc\fixture'
        $compilation = [pscustomobject]@{ workPath = 'D:\a\_temp\nc/fixture'; upstreamCommit = 'c' * 40
            compilationInputsHash = 'a' * 64; patchesSha256 = 'B' * 64
            vcToolsVersion = 'fixture-vc'; windowsSdkVersion = 'fixture-sdk'; imageVersion = 'fixture-image' }
        . $guardBlock
        if ($identityMismatches.Count -ne 1 -or $identityMismatches[0] -cne 'workPath') {
            throw 'Mixed-separator metadata must fail only the unnormalized workPath comparison.'
        }
        $compilation.workPath = $WorkDir
        . $guardBlock
        if ($identityMismatches.Count) { throw 'Consistent compilation identity was rejected.' }
        foreach ($field in @('workPath','compilationInputsHash','patchesSha256','vcToolsVersion','windowsSdkVersion','imageVersion')) {
            $saved = $compilation.$field; $compilation.$field = 'incorrect-fixture-value'
            . $guardBlock
            if ($identityMismatches.Count -ne 1 -or $identityMismatches[0] -cne $field) {
                throw "Production identity comparison no longer enforces $field."
            }
            $compilation.$field = $saved
        }
        if ($IsWindows) {
            # Exercise the producer's actual normalization statement on Windows.
            $probeTokens = $null; $probeErrors = $null
            $probeAst = [Management.Automation.Language.Parser]::ParseFile($PSCommandPath, [ref]$probeTokens, [ref]$probeErrors)
            $assignment = $probeAst.Find({ param($node)
                $node -is [Management.Automation.Language.AssignmentStatementAst] -and
                $node.Left.Extent.Text -eq '$fixture'
            }, $true)
            $normalize = [scriptblock]::Create($assignment.Extent.Text)
            foreach ($spelling in @('D:\a\_temp\nc','D:/a/_temp/nc','D:\a/_temp\nc')) {
                $WorkDir = $spelling
                . $normalize
                if ($fixture -cne 'D:\a\_temp\nc\fixture') { throw 'Fixture normalization changed with Windows separator spelling.' }
            }
        }
    }
    Restore-ProbeEnvironment $initial
    Write-Host 'Compilation identity regressions passed: mixed-separator mismatch identified; all six field guards enforced.'
    Write-Host 'Portable environment tests passed: actual PATH setup and success/failure restoration; metrics expose sizes only.'
    if (!$Native) { return }
    # Native diagnostic only: measure the old repeated initializer, then restore
    # the entire original environment before exercising the corrected stage path.
    $legacy = @()
    try {
        for ($i = 1; $i -le 6; $i++) {
            $Stage = "legacy-$i"; $ReuseToolchain = $false
            Write-StageEnvironmentMetrics 'before-initialization'
            try { Enter-NativeToolchain }
            catch {
                if ($_.Exception.Message -notlike '*The input line is too long*') { throw }
                $legacy += @{ invocation = $i; outcome = 'cmd-input-line-too-long' }
                break
            }
            Write-StageEnvironmentMetrics 'after-initialization'
            $legacy += @{ invocation = $i; outcome = 'initialized' }
            $env:PATH = "$WorkDir/deps/arm64-native/bin;$WorkDir/deps/arm64-native/tools/Qt6/bin;$env:PATH"
        }
    } finally {
        Restore-ProbeEnvironment $initial
    }
    $legacy | ConvertTo-Json | Set-Content "$WorkDir/logs/legacy-initialization.json"
    Enter-NativeToolchain
    $ready = [Environment]::GetEnvironmentVariables('Process')
    $identity = Get-ToolchainIdentity
    $identity | ConvertTo-Json -Depth 6 | Set-Content "$WorkDir/logs/toolchain-identity.json"
    # Run the actual stage wrapper with real native compiler hashing, metadata
    # validation, Python comparison, cmake --install and ctest. Application/MSI
    # bodies are explicit harmless fixtures: no Nextcloud compilation or package.
    $fixture = [IO.Path]::GetFullPath("$WorkDir/fixture")
    New-Item -ItemType Directory -Force "$fixture/scripts", "$fixture/logs", "$fixture/client-build", "$fixture/output" | Out-Null
    Copy-Item "$PSScriptRoot/run-build-stage.ps1", "$PSScriptRoot/stage-provenance.py", "$PSScriptRoot/dependency-cache.py" "$fixture/scripts/"
    ". '$($PSScriptRoot.Replace("'","''"))/common.ps1'" | Set-Content "$fixture/scripts/common.ps1"
    Copy-Item "$WorkDir/logs/toolchain-identity.json" "$fixture/logs/"
    '{}' | Set-Content "$fixture/logs/toolchain-info.json"
    $source = (Read-Lock).upstream.commit
    $metadata = @{ workPath = $fixture; upstreamCommit = $source
        compilationInputsHash = Get-CompilationInputHash -SourceCommit $source
        patchesSha256 = (Get-FileHash "$productionRoot/patches/manifest.json").Hash
        vcToolsVersion = $env:VCToolsVersion; windowsSdkVersion = $env:WindowsSDKVersion
        imageVersion = $env:ImageVersion; dependencyRestoreSha256 = $null
        toolchainIdentitySha256 = (Get-FileHash "$fixture/logs/toolchain-identity.json").Hash.ToLowerInvariant() }
    $metadata | ConvertTo-Json | Set-Content "$fixture/logs/compiled-checkpoint.json"
    'file(WRITE "${CMAKE_CURRENT_LIST_DIR}/installed-fixture.txt" "fixture only")' | Set-Content "$fixture/client-build/cmake_install.cmake"
    $cmake = (Get-Command cmake.exe).Source.Replace('\','/')
    "add_test(environment_fixture `"$cmake`" -E true)" | Set-Content "$fixture/client-build/CTestTestfile.cmake"
    @'
param([string]$WorkDir)
$env:PATH = 'C:/fixture-only'
$env:QT_PLUGIN_PATH = 'fixture-mutated'
$env:QT_QUICK_BACKEND = 'software'
Remove-Item Env:QML_IMPORT_PATH -ErrorAction SilentlyContinue
$env:NC_STAGE_FIXTURE_ADDED = 'must be removed'
if ($env:NC_STAGE_FIXTURE_FAIL -eq 'true') { throw 'expected fixture payload failure' }
'@ | Set-Content "$fixture/scripts/package.ps1"
    Copy-Item "$fixture/scripts/package.ps1" "$fixture/scripts/verify-build.ps1"
    'print("Environment probe: evidence payload fixture only; not a candidate.")' | Set-Content "$fixture/scripts/make-evidence.py"
    $completed = @()
    for ($round = 1; $round -le 2; $round++) {
        foreach ($stageName in @('InstallToStage','UpstreamTests','Package','Verify','Evidence')) {
            $fixtureArgument = if ($round -eq 1) { $fixture.Replace('\','/') } else { $fixture }
            & "$fixture/scripts/run-build-stage.ps1" -WorkDir $fixtureArgument -Stage $stageName -ReuseToolchain
            Assert-ProbeEnvironment $ready
            $completed += @{ round = $round; stage = $stageName; reused = $true; result = 'passed' }
        }
    }
    $env:NC_STAGE_FIXTURE_FAIL = 'true'
    $failureEnvironment = [Environment]::GetEnvironmentVariables('Process')
    $failure = $null
    try { & "$fixture/scripts/run-build-stage.ps1" -WorkDir $fixture -Stage Package -ReuseToolchain }
    catch { $failure = $_.Exception.Message }
    if ($failure -cne 'expected fixture payload failure') { throw 'Stage payload failure was not propagated.' }
    Assert-ProbeEnvironment $failureEnvironment
    Restore-ProbeEnvironment $ready
    # A changed compiler fingerprint must still fail the actual Python comparator.
    $originalIdentity = [IO.File]::ReadAllBytes("$fixture/logs/toolchain-identity.json")
    try {
        $identity.compilerFiles['cl.exe'] = '0' * 64
        $identity | ConvertTo-Json -Depth 6 | Set-Content "$fixture/logs/toolchain-identity.json"
        $metadata.toolchainIdentitySha256 = (Get-FileHash "$fixture/logs/toolchain-identity.json").Hash.ToLowerInvariant()
        $metadata | ConvertTo-Json | Set-Content "$fixture/logs/compiled-checkpoint.json"
        $failure = $null
        try { & "$fixture/scripts/run-build-stage.ps1" -WorkDir $fixture -Stage InstallToStage -ReuseToolchain }
        catch { $failure = $_.Exception.Message }
        if ($failure -notlike '*failed with exit code*') { throw 'Changed compiler identity was not rejected.' }
        Assert-ProbeEnvironment $ready
    } finally {
        [IO.File]::WriteAllBytes("$fixture/logs/toolchain-identity.json", $originalIdentity)
        $metadata.toolchainIdentitySha256 = (Get-FileHash "$fixture/logs/toolchain-identity.json").Hash.ToLowerInvariant()
        $metadata | ConvertTo-Json | Set-Content "$fixture/logs/compiled-checkpoint.json"
    }
    # Validate the actual application's linker flags on a tiny native MODULE,
    # not Nextcloud or a cached dependency. MODULE has its own CMake flag family.
    $buildTokens = $null; $buildErrors = $null
    $buildAst = [Management.Automation.Language.Parser]::ParseFile(
        "$PSScriptRoot/build-arm64.ps1", [ref]$buildTokens, [ref]$buildErrors)
    $arguments = $buildAst.Find({ param($node)
        $node -is [Management.Automation.Language.AssignmentStatementAst] -and
        $node.Left.Extent.Text -eq '$baseArgs'
    }, $true)
    $hardening = @($arguments.FindAll({ param($node)
        $node -is [Management.Automation.Language.StringConstantExpressionAst] -and
        $node.Value -match '^-DCMAKE_(C|CXX|EXE_LINKER|SHARED_LINKER|MODULE_LINKER)_FLAGS='
    }, $true) | ForEach-Object { $_.Value })
    if ($hardening.Count -ne 5) { throw 'Expected all five application compiler/linker hardening flags.' }
    $module = "$WorkDir/module-probe"
    New-Item -ItemType Directory -Force $module | Out-Null
    "cmake_minimum_required(VERSION 3.21)`nproject(NativeCfgProbe LANGUAGES CXX)`nadd_library(native_cfg_probe MODULE probe.cpp)" |
        Set-Content "$module/CMakeLists.txt"
    'extern "C" __declspec(dllexport) int probe(int (*callback)()) { return callback(); }' |
        Set-Content "$module/probe.cpp"
    Invoke-Checked cmake (@('-S',$module,'-B',"$module/build",'-G','Ninja','-DCMAKE_BUILD_TYPE=Release',
        "-DCMAKE_LIBRARY_OUTPUT_DIRECTORY=$module/output","-DCMAKE_RUNTIME_OUTPUT_DIRECTORY=$module/output") + $hardening)
    Invoke-Checked cmake @('--build',"$module/build")
    Invoke-Checked python @("$PSScriptRoot/pe_audit.py","$module/output",'--require-mitigations',
        '--system-dir',"$env:SystemRoot/System32",'--output',"$WorkDir/logs/native-module-hardening.json")
    $moduleAudit = @(Get-Content "$WorkDir/logs/native-module-hardening.json" -Raw | ConvertFrom-Json)
    if (@($moduleAudit | Where-Object { $_.path -eq 'native_cfg_probe.dll' -and
        $_.machine -ceq 'aa64' -and $_.mitigations.cfg }).Count -ne 1) {
        throw 'Native MODULE hardening regression failed.'
    }
    Restore-ProbeEnvironment $initial
    # Standalone stages initialize themselves but leave their caller unchanged.
    for ($i = 1; $i -le 2; $i++) {
        & "$fixture/scripts/run-build-stage.ps1" -WorkDir $fixture -Stage InstallToStage
        Assert-ProbeEnvironment $initial
    }
    @{ result = 'passed'; reusedStageCalls = $completed.Count; standaloneStageCalls = 2
       moduleHardening = 'passed'; mixedSeparatorStageCalls = 5; payloadFailurePropagated = $true; changedCompilerRejected = $true; environmentRestored = $true
       nextcloudCompiled = $false; installerValidated = $false; legacy = $legacy } |
        ConvertTo-Json -Depth 5 | Set-Content "$WorkDir/logs/environment-probe-result.json"
    Copy-Item "$fixture/logs/stage-environment.jsonl" "$WorkDir/logs/repeated-stage-environment.jsonl"
    Write-Host 'Native ARM64 stage initialization probe passed; no Nextcloud or dependency compilation performed.'
} finally {
    Restore-ProbeEnvironment $initial
    if (Test-Path "$WorkDir/fixture/logs") {
        Copy-Item "$WorkDir/fixture/logs" "$WorkDir/logs/fixture" -Recurse -Force
    }
    if (Test-Path "$WorkDir/fixture/logs/stage-environment.jsonl") {
        Copy-Item "$WorkDir/fixture/logs/stage-environment.jsonl" "$WorkDir/logs/repeated-stage-environment.jsonl"
    }
}
