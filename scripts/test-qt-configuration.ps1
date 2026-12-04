# SPDX-License-Identifier: GPL-2.0-or-later
function Test-QtConfiguration {
    param([string]$WorkDir)
    Invoke-Checked cmake @('-S',"$script:ProjectRoot/tools/qt-preflight",'-B',"$WorkDir/qt-preflight",'-G','Ninja',
        '-DCMAKE_BUILD_TYPE=Release',"-DCMAKE_TOOLCHAIN_FILE=$WorkDir/vcpkg/scripts/buildsystems/vcpkg.cmake",
        '-DVCPKG_MANIFEST_MODE=OFF','-DVCPKG_TARGET_TRIPLET=arm64-native',"-DVCPKG_INSTALLED_DIR=$WorkDir/deps")
    Invoke-Checked cmake @('--build',"$WorkDir/qt-preflight",'--parallel',$env:CMAKE_BUILD_PARALLEL_LEVEL)
}
