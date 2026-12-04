# SPDX-License-Identifier: GPL-2.0-or-later
[CmdletBinding()]
param(
    [string]$WorkDir = "$PSScriptRoot/../.work/build",
    [ValidatePattern('^(v[0-9]+\.[0-9]+\.[0-9]+)?$')][string]$UpstreamTag,
    [ValidatePattern('^([a-f0-9]{40})?$')][string]$ExpectedCommit
)
. "$PSScriptRoot/common.ps1"
$WorkDir = [IO.Path]::GetFullPath($WorkDir)
$lock = Read-Lock
New-Item -ItemType Directory -Force "$WorkDir/logs" | Out-Null
Start-Transcript "$WorkDir/logs/build.log"
try {
    Enter-NativeToolchain
    if ($WorkDir.Length -gt 30) { throw 'Qt requires a short work path. Use -WorkDir C:/nc or map the repository with subst (see build workflow).' }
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
    $vcpkg = "$WorkDir/vcpkg"
    Get-PinnedRepository $lock.vcpkg.repository $lock.vcpkg.commit $vcpkg
    Get-VerifiedDownload $lock.vcpkg.tool.url $lock.vcpkg.tool.sha256 "$vcpkg/vcpkg.exe"
    $env:VCPKG_ROOT = $vcpkg
    $env:VCPKG_DOWNLOADS = "$WorkDir/downloads/vcpkg"
    New-Item -ItemType Directory -Force $env:VCPKG_DOWNLOADS | Out-Null

    # Export the reviewed Qt 6.11.2 recipe from its immutable tree; all other
    # recipes come from the locked registry. vcpkg applies the HSTS source patch.
    $overlay = "$WorkDir/overlay/qtbase"
    New-Item -ItemType Directory -Force $overlay | Out-Null
    Invoke-Checked git @('-C', $vcpkg, 'fetch', '--no-tags', '--depth=1', 'origin', $lock.vcpkg.qtRecipeCommit)
    Invoke-Checked git @('-C', $vcpkg, 'archive', '--format=tar', "--output=$WorkDir/qt-recipe.tar", $lock.vcpkg.qtRecipeTree)
    Invoke-Checked tar @('-xf', "$WorkDir/qt-recipe.tar", '-C', $overlay)
    Copy-Item "$script:ProjectRoot/patches/dependencies/0001-qtbase-hsts-expired-policy.patch" "$overlay/hsts.patch"
    $recipe = Get-Content "$overlay/portfile.cmake" -Raw
    $needle = 'set(${PORT}_PATCHES'
    if ([regex]::Matches($recipe, [regex]::Escape($needle)).Count -ne 1) { throw 'Qt recipe patch list changed.' }
    $recipe.Replace($needle, "$needle`n        hsts.patch") | Set-Content "$overlay/portfile.cmake" -Encoding utf8
    Invoke-Checked "$vcpkg/vcpkg.exe" @('install', "--x-manifest-root=$script:ProjectRoot/config",
        "--x-install-root=$WorkDir/deps", "--overlay-ports=$WorkDir/overlay", "--overlay-triplets=$script:ProjectRoot/config",
        '--triplet=arm64-native', '--host-triplet=arm64-native', '--no-binarycaching', '--clean-after-build', '--disable-metrics')
    $prefix = "$WorkDir/deps/arm64-native"
    $qtBin = "$prefix/tools/Qt6/bin"
    $env:PATH = "$prefix/bin;$qtBin;$env:PATH"
    $env:PKG_CONFIG_PATH = "$prefix/lib/pkgconfig"

    # Official libp11 makefiles; command-line MACHINE overrides their x64 default.
    Get-VerifiedDownload $lock.libp11.url $lock.libp11.sha256 "$WorkDir/downloads/libp11.tar.gz"
    New-Item -ItemType Directory -Force "$WorkDir/libp11" | Out-Null
    Invoke-Checked tar @('-xzf', "$WorkDir/downloads/libp11.tar.gz", '--strip-components=1', '-C', "$WorkDir/libp11")
    Push-Location "$WorkDir/libp11/src"
    try { Invoke-Checked nmake @('/nologo', '/f', 'Makefile.mak', "OPENSSL_DIR=$prefix", 'BUILD_FOR=WIN64', 'MACHINE=/MACHINE:ARM64', 'all') }
    finally { Pop-Location }
    foreach ($f in @('libp11.h','p11_err.h','p11_ver.h')) { Copy-Item "$WorkDir/libp11/src/$f" "$prefix/include/" }
    foreach ($f in @('libp11','pkcs11','pkcs11prov')) {
        Copy-Item "$WorkDir/libp11/src/$f.dll" "$prefix/bin/"
        Copy-Item "$WorkDir/libp11/src/$f.lib" "$prefix/lib/"
    }
    $pc = Get-Content "$WorkDir/libp11/src/libp11.pc.in" -Raw
    $pc = $pc.Replace('@prefix@', $prefix.Replace('\','/')).Replace('@exec_prefix@','${prefix}').Replace('@libdir@','${prefix}/lib').Replace('@includedir@','${prefix}/include').Replace('@VERSION@',$lock.libp11.version).Replace('-lp11','-llibp11')
    $pc | Set-Content "$prefix/lib/pkgconfig/libp11.pc" -Encoding ascii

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
    $baseArgs = @('-G','Ninja','-DCMAKE_BUILD_TYPE=Release', "-DCMAKE_TOOLCHAIN_FILE=$toolchain",
        '-DVCPKG_MANIFEST_MODE=OFF', '-DVCPKG_TARGET_TRIPLET=arm64-native', "-DVCPKG_INSTALLED_DIR=$WorkDir/deps")
    Invoke-Checked cmake (@('-S',"$script:ProjectRoot/tools/icon-tools",'-B',"$WorkDir/icon-tools") + $baseArgs)
    Invoke-Checked cmake @('--build',"$WorkDir/icon-tools",'--parallel','4')
    $python = (Get-Command python.exe).Source
    "@echo off`r`n`"$python`" `"$script:ProjectRoot/tools/icon-tools/icotool.py`" %*" | Set-Content "$WorkDir/icotool.cmd" -Encoding ascii
    $pkgconf = @(Get-ChildItem "$prefix/tools/pkgconf" -Filter '*.exe' | Where-Object { $_.Name -match '^(pkgconf|pkg-config)' })[0].FullName
    Invoke-Checked cmake (@('-S',"$WorkDir/desktop",'-B',"$WorkDir/client-build") + $baseArgs + @(
        "-DCMAKE_INSTALL_PREFIX=$WorkDir/stage", "-DPKG_CONFIG_EXECUTABLE=$pkgconf",
        "-DSVG_CONVERTER=$WorkDir/icon-tools/nc-svg-render.exe", "-DIcoTool_EXECUTABLE=$WorkDir/icotool.cmd",
        "-DWIX_SDK_PATH=$WorkDir/wix-sdk", '-DBUILD_UPDATER=OFF','-DWITH_CRASHREPORTER=OFF',
        '-DBUILD_TESTING=ON','-DBUILD_SHELL_INTEGRATION=ON','-DBUILD_WIN_TOOLS=ON','-DBUILD_WIN_MSI=ON',
        '-DTOKEN_AUTH_ONLY=OFF','-DMIRALL_VERSION_SUFFIX=','-DPLUGINDIR=bin'))
    Invoke-Checked cmake @('--build',"$WorkDir/client-build",'--parallel','4')
    $env:PATH = "$WorkDir/client-build/bin;$env:PATH"
    Invoke-Checked ctest @('--test-dir',"$WorkDir/client-build",'--output-on-failure','--timeout','300',
        '--no-tests=error','--output-junit',"$WorkDir/logs/ctest.xml")
    Invoke-Checked cmake @('--install',"$WorkDir/client-build")
    & "$PSScriptRoot/package.ps1" -WorkDir $WorkDir
    & "$PSScriptRoot/verify-build.ps1" -WorkDir $WorkDir
    @{
        runnerImage = $env:ImageOS; runnerImageVersion = $env:ImageVersion
        windowsVersion = [Environment]::OSVersion.VersionString
        processArchitecture = [Runtime.InteropServices.RuntimeInformation]::ProcessArchitecture.ToString()
        compilerFileVersion = (Get-Item (Get-Command cl.exe).Source).VersionInfo.FileVersion
        vcToolsVersion = $env:VCToolsVersion; windowsSdkVersion = $env:WindowsSDKVersion
        cmake = (& cmake --version | Select-Object -First 1)
        ninja = (& ninja --version); python = (& python --version); dotnet = (& dotnet --version)
        orchestrationCommit = $env:GITHUB_SHA
    } | ConvertTo-Json | Set-Content "$WorkDir/output/toolchain-info.json"
    Invoke-Checked python @("$PSScriptRoot/make-evidence.py", $WorkDir, $script:ProjectRoot)
    Write-Host "Verified candidate artifacts: $WorkDir/output (publication requires separate approval)."
} finally { Stop-Transcript }
