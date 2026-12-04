# SPDX-License-Identifier: GPL-2.0-or-later
# Source-only dependency preparation. Never fetches or executes Nextcloud source.
function Install-Dependencies {
    param([string]$WorkDir, [string]$CacheDir, [switch]$SourceOnly,
          [ValidateSet('base','icons','qml','full')][string]$Phase = 'full', [switch]$RequireCache)
    $lock = Read-Lock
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

    $manifestDir = "$WorkDir/manifest"
    New-Item -ItemType Directory -Force $manifestDir | Out-Null
    # Keep identical QtBase features in every phase, so their package ABIs match.
    $manifest = Get-Content "$script:ProjectRoot/config/vcpkg.json" -Raw | ConvertFrom-Json
    if ($Phase -ne 'full') {
        $names = @('qtbase','openssl','zlib','sqlite3','pkgconf','cmocka')
        if ($Phase -eq 'icons') { $names += 'qtsvg' }
        if ($Phase -eq 'qml') { $names += @('qtdeclarative','qtshadertools','qtsvg') }
        $manifest.dependencies = @($manifest.dependencies | Where-Object {
            $name = if ($_ -is [string]) { $_ } else { $_.name }
            $name -in $names
        })
    }
    $manifest | ConvertTo-Json -Depth 20 | Set-Content "$manifestDir/vcpkg.json" -Encoding utf8
    $args = @('install', "--x-manifest-root=$manifestDir", "--x-install-root=$WorkDir/deps",
        "--overlay-ports=$WorkDir/overlay", "--overlay-triplets=$script:ProjectRoot/config",
        '--triplet=arm64-native', '--host-triplet=arm64-native', '--clean-buildtrees-after-build', '--clean-packages-after-build', '--disable-metrics')
    $env:VCPKG_BINARY_SOURCES = 'clear'
    if ($SourceOnly) { $args += '--no-binarycaching' }
    elseif ($CacheDir) {
        $CacheDir = [IO.Path]::GetFullPath($CacheDir)
        if ($CacheDir.IndexOfAny([char[]]";,`r`n") -ge 0) { throw 'Unsafe binary-cache path.' }
        New-Item -ItemType Directory -Force $CacheDir | Out-Null
        $env:VCPKG_BINARY_SOURCES = "clear;files,$CacheDir,readwrite"
    }
    if ($RequireCache) {
        if (!$CacheDir -or $SourceOnly) { throw 'Cache verification requires a binary cache.' }
        $args += '--only-binarycaching'
    }
    $timer = [Diagnostics.Stopwatch]::StartNew()
    try { Invoke-Checked "$vcpkg/vcpkg.exe" $args }
    finally {
        @{ phase = $Phase; elapsedSeconds = $timer.Elapsed.TotalSeconds
           requireCache = [bool]$RequireCache; sourceOnly = [bool]$SourceOnly
           concurrency = $env:VCPKG_MAX_CONCURRENCY } | ConvertTo-Json |
            Set-Content "$WorkDir/logs/dependency-timing.json"
    }
}
