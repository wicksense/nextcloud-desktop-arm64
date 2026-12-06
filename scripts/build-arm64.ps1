# SPDX-License-Identifier: GPL-2.0-or-later
[CmdletBinding()]
param(
    [string]$WorkDir = "$PSScriptRoot/../.work/build",
    [ValidatePattern('^(v[0-9]+\.[0-9]+\.[0-9]+)?$')][string]$UpstreamTag,
    [ValidatePattern('^([a-f0-9]{40})?$')][string]$ExpectedCommit,
    [string]$CacheDir,
    [switch]$SourceOnly,
    [ValidateSet('All','Compile')][string]$Phase = 'All',
    [ValidatePattern('^([A-Za-z][A-Za-z0-9_]*Test)?$')][string]$DiagnosticTest
)
. "$PSScriptRoot/common.ps1"
$WorkDir = [IO.Path]::GetFullPath($WorkDir)
$lock = Read-Lock
New-Item -ItemType Directory -Force "$WorkDir/logs" | Out-Null
Start-Transcript "$WorkDir/logs/build.log"
try {
    Enter-NativeToolchain
    if ($WorkDir.Length -gt 30) { throw 'Qt requires a short physical work path. Use -WorkDir C:/nc (see build workflow).' }
    Get-ToolchainIdentity | ConvertTo-Json -Depth 6 | Set-Content "$WorkDir/logs/toolchain-identity.json"
    $computer = Get-CimInstance Win32_ComputerSystem
    @{ logicalProcessors = $computer.NumberOfLogicalProcessors; memoryBytes = $computer.TotalPhysicalMemory
       workPath = $WorkDir; volumes = @(Get-CimInstance Win32_LogicalDisk | Select-Object DeviceID, FreeSpace, Size) } |
        ConvertTo-Json -Depth 4 | Tee-Object -FilePath "$WorkDir/logs/runner-resources.json" | Write-Host
    Invoke-Checked cmake @('--version')
    Invoke-Checked ninja @('--version')
    Invoke-Checked python @('--version')
    Invoke-Checked dotnet @('--info')
    & "$PSScriptRoot/fetch-upstream.ps1" -WorkDir $WorkDir -UpstreamTag $UpstreamTag -ExpectedCommit $ExpectedCommit
    & "$PSScriptRoot/apply-patches.ps1" -SourceDir "$WorkDir/desktop"
    $sourceLock = Get-Content "$WorkDir/source-lock.json" -Raw | ConvertFrom-Json
    . "$PSScriptRoot/dependencies.ps1"
    # Keep library source compilation in the producer-only workflow. The explicit
    # SourceOnly switch retains the original uncached fallback for diagnosis.
    try { Install-Dependencies -WorkDir $WorkDir -CacheDir $CacheDir -SourceOnly:$SourceOnly -RequireCache:([bool]$CacheDir -and !$SourceOnly) }
    catch {
        if ($CacheDir -and !$SourceOnly) { throw "Dependency cache incomplete. Run the Native ARM64 dependency cache workflow, or select source_only for the explicit uncached fallback. $($_.Exception.Message)" }
        throw
    }
    $vcpkg = "$WorkDir/vcpkg"
    $prefix = "$WorkDir/deps/arm64-native"
    $qtBin = "$prefix/tools/Qt6/bin"
    $pathEntries = [Collections.Generic.HashSet[string]]::new([StringComparer]::OrdinalIgnoreCase)
    $env:PATH = ((@("$prefix/bin", $qtBin) + @($env:PATH -split ';')) | Where-Object {
        $_ -and $pathEntries.Add($_.Replace('/', '\').TrimEnd('\'))
    }) -join ';'
    # Build tools/tests live outside Qt's tools directory. Give them the pinned
    # plugin/QML trees explicitly; installed-client verification clears these.
    $env:QT_PLUGIN_PATH = "$prefix/Qt6/plugins"
    $env:QML_IMPORT_PATH = "$prefix/Qt6/qml"
    $env:QML2_IMPORT_PATH = $env:QML_IMPORT_PATH
    $env:PKG_CONFIG_PATH = "$prefix/lib/pkgconfig"
    . "$PSScriptRoot/test-qt-configuration.ps1"
    Test-QtConfiguration -WorkDir $WorkDir

    # Official libp11 makefiles; command-line MACHINE overrides their x64 default.
    Get-VerifiedDownload $lock.libp11.url $lock.libp11.sha256 "$WorkDir/downloads/libp11.tar.gz"
    New-Item -ItemType Directory -Force "$WorkDir/libp11" | Out-Null
    Invoke-Checked tar @('-xzf', "$WorkDir/downloads/libp11.tar.gz", '--strip-components=1', '-C', "$WorkDir/libp11")
    Push-Location "$WorkDir/libp11/src"
    try { Invoke-Checked nmake @('/nologo', '/f', 'Makefile.mak', "OPENSSL_DIR=$prefix", 'BUILD_FOR=WIN64', 'MACHINE=/MACHINE:ARM64 /guard:cf /HIGHENTROPYVA', 'CC=cl /guard:cf', 'all') }
    finally { Pop-Location }
    foreach ($f in @('libp11.h','p11_err.h','p11_ver.h')) { Copy-Item "$WorkDir/libp11/src/$f" "$prefix/include/" }
    foreach ($f in @('libp11','pkcs11','pkcs11prov')) {
        Copy-Item "$WorkDir/libp11/src/$f.dll" "$prefix/bin/"
        Copy-Item "$WorkDir/libp11/src/$f.lib" "$prefix/lib/"
    }
    $pc = Get-Content "$WorkDir/libp11/src/libp11.pc.in" -Raw
    $pc = $pc.Replace('@prefix@', $prefix.Replace('\','/')).Replace('@exec_prefix@','${prefix}').Replace('@libdir@','${prefix}/lib').Replace('@includedir@','${prefix}/include').Replace('@VERSION@',$lock.libp11.version).Replace('-lp11','-llibp11')
    $pc | Set-Content "$prefix/lib/pkgconfig/libp11.pc" -Encoding ascii

    # Retain corresponding source and licence for supplier native WiX actions.
    Get-PinnedRepository 'https://github.com/wixtoolset/wix.git' $lock.wix.sourceCommit "$WorkDir/wix-source"

    # The only NuGet inputs are the five reviewed, hash-pinned WiX packages.
    $feed = "$WorkDir/downloads/nuget"
    New-Item -ItemType Directory -Force $feed, "$WorkDir/wix-sdk/inc", "$WorkDir/wix-sdk/lib/arm64" | Out-Null
    foreach ($p in $lock.wix.packages) {
        $file = "$feed/$($p.id).$($lock.wix.version).nupkg"
        Get-VerifiedDownload $p.url $p.sha256 $file
        Invoke-Checked dotnet @('nuget','verify','--all', $file)
        $unpacked = "$WorkDir/wix-packages/$($p.id)"
        Expand-Archive -LiteralPath $file -DestinationPath $unpacked
        if ($p.id -in @('wixtoolset.wcautil','wixtoolset.dutil')) {
            Copy-Item "$unpacked/build/native/include/*.h" "$WorkDir/wix-sdk/inc/"
            Copy-Item "$unpacked/build/native/v14/ARM64/*.lib" "$WorkDir/wix-sdk/lib/arm64/"
        }
    }
    "<configuration><packageSources><clear/><add key=`"reviewed-local`" value=`"$feed`"/></packageSources></configuration>" | Set-Content "$WorkDir/NuGet.Config"
    Invoke-Checked dotnet @('tool','install','wix','--version', $lock.wix.version,'--allow-roll-forward',
        '--tool-path', "$WorkDir/wix-cli",'--configfile',"$WorkDir/NuGet.Config")
    $env:DOTNET_ROLL_FORWARD = 'Major'

    # Render upstream SVGs with our freshly source-built Qt, avoiding an unrelated
    # binary image-converter distribution. No application image assets are changed.
    $toolchain = "$vcpkg/scripts/buildsystems/vcpkg.cmake"
    # INIT fragments are extended by CMake's platform defaults. Setting the
    # cached FLAGS variables instead discards /EHsc, /GR and Windows defaults.
    $baseArgs = @('-G','Ninja','-DCMAKE_BUILD_TYPE=Release','-DCMAKE_EXPORT_COMPILE_COMMANDS=ON',
        '-DCMAKE_C_FLAGS_INIT=/guard:cf','-DCMAKE_CXX_FLAGS_INIT=/guard:cf',
        '-DCMAKE_EXE_LINKER_FLAGS_INIT=/guard:cf','-DCMAKE_SHARED_LINKER_FLAGS_INIT=/guard:cf','-DCMAKE_MODULE_LINKER_FLAGS_INIT=/guard:cf', "-DCMAKE_TOOLCHAIN_FILE=$toolchain",
        '-DVCPKG_MANIFEST_MODE=OFF', '-DVCPKG_TARGET_TRIPLET=arm64-native', "-DVCPKG_INSTALLED_DIR=$WorkDir/deps")
    & "$PSScriptRoot/test-compiler-configuration.ps1" -WorkDir $WorkDir
    Invoke-Checked cmake (@('-S',"$script:ProjectRoot/tools/icon-tools",'-B',"$WorkDir/icon-tools") + $baseArgs)
    Invoke-Checked python @("$PSScriptRoot/compiler_configuration.py","$WorkDir/icon-tools",'--output',"$WorkDir/logs/icon-tool-compiler-configuration.json")
    Invoke-Checked cmake @('--build',"$WorkDir/icon-tools",'--parallel',$env:CMAKE_BUILD_PARALLEL_LEVEL)
    . "$PSScriptRoot/test-icon-renderer.ps1"
    Test-IconRenderer -WorkDir $WorkDir -SvgPath "$WorkDir/desktop/theme/colored/state-error.svg"
    $python = (Get-Command python.exe).Source
    "@echo off`r`n`"$python`" `"$script:ProjectRoot/tools/icon-tools/icotool.py`" %*" | Set-Content "$WorkDir/icotool.cmd" -Encoding ascii
    $pkgconf = @(Get-ChildItem "$prefix/tools/pkgconf" -Filter '*.exe' | Where-Object { $_.Name -match '^(pkgconf|pkg-config)' })[0].FullName
    Invoke-Checked cmake (@('-S',"$WorkDir/desktop",'-B',"$WorkDir/client-build") + $baseArgs + @(
        "-DCMAKE_INSTALL_PREFIX=$WorkDir/stage", "-DPKG_CONFIG_EXECUTABLE=$pkgconf",
        "-DSVG_CONVERTER=$WorkDir/icon-tools/nc-svg-render.exe", "-DIcoTool_EXECUTABLE=$WorkDir/icotool.cmd",
        "-DWIX_SDK_PATH=$WorkDir/wix-sdk", '-DBUILD_UPDATER=OFF','-DWITH_CRASHREPORTER=OFF',
        '-DBUILD_TESTING=ON','-DBUILD_SHELL_INTEGRATION=ON','-DBUILD_WIN_TOOLS=ON','-DBUILD_WIN_MSI=ON',
        '-DTOKEN_AUTH_ONLY=OFF','-DMIRALL_VERSION_SUFFIX=','-DPLUGINDIR=bin'))
    Invoke-Checked python @("$PSScriptRoot/compiler_configuration.py","$WorkDir/client-build",'--application',
        '--output',"$WorkDir/logs/application-compiler-configuration.json")
    if ($DiagnosticTest) {
        # Diagnostic workflow only: build the original upstream test target and
        # native installer helper, never create a verified installer artifact.
        Invoke-Checked cmake @('--build',"$WorkDir/client-build",'--target',$DiagnosticTest,'NCMsiHelper64',
            '--parallel',$env:CMAKE_BUILD_PARALLEL_LEVEL)
        & "$PSScriptRoot/diagnose-test.ps1" -WorkDir $WorkDir -TestName $DiagnosticTest
        return
    }
    Invoke-Checked cmake @('--build',"$WorkDir/client-build",'--parallel',$env:CMAKE_BUILD_PARALLEL_LEVEL)
    @{
        runnerImage = $env:ImageOS; runnerImageVersion = $env:ImageVersion
        windowsVersion = [Environment]::OSVersion.VersionString
        processArchitecture = [Runtime.InteropServices.RuntimeInformation]::ProcessArchitecture.ToString()
        compilerFileVersion = (Get-Item (Get-Command cl.exe).Source).VersionInfo.FileVersion
        vcToolsVersion = $env:VCToolsVersion; windowsSdkVersion = $env:WindowsSDKVersion
        cmake = (& cmake --version | Select-Object -First 1)
        ninja = (& ninja --version); python = (& python --version); dotnet = (& dotnet --version)
        orchestrationCommit = $env:GITHUB_SHA
    } | ConvertTo-Json | Set-Content "$WorkDir/logs/toolchain-info.json"
    @{ workPath = $WorkDir; orchestrationCommit = $env:GITHUB_SHA
       upstreamCommit = $sourceLock.commit
       compilationInputsHash = Get-CompilationInputHash -SourceCommit $sourceLock.commit
       patchesSha256 = (Get-FileHash "$script:ProjectRoot/patches/manifest.json").Hash
       vcToolsVersion = $env:VCToolsVersion; windowsSdkVersion = $env:WindowsSDKVersion
       imageVersion = $env:ImageVersion
       toolchainIdentitySha256 = (Get-FileHash "$WorkDir/logs/toolchain-identity.json" -Algorithm SHA256).Hash.ToLowerInvariant()
       dependencyRestoreSha256 = if (Test-Path "$WorkDir/logs/cache-restore.json") { (Get-FileHash "$WorkDir/logs/cache-restore.json" -Algorithm SHA256).Hash.ToLowerInvariant() } else { $null }
       workflowRef = $env:GITHUB_WORKFLOW_REF; runId = $env:GITHUB_RUN_ID; runAttempt = $env:GITHUB_RUN_ATTEMPT } | ConvertTo-Json | Set-Content "$WorkDir/logs/compiled-checkpoint.json"
    if ($Phase -eq 'Compile') { return }
    foreach ($stage in @('InstallToStage','UpstreamTests','Package','Verify','Evidence')) {
        & "$PSScriptRoot/run-build-stage.ps1" -WorkDir $WorkDir -Stage $stage -ReuseToolchain
    }
    Write-Host "Verified candidate artifacts: $WorkDir/output (publication requires separate approval)."
} finally { Stop-Transcript }
