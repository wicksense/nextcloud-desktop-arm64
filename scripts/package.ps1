# SPDX-License-Identifier: GPL-2.0-or-later
[CmdletBinding()]
param([Parameter(Mandatory)][string]$WorkDir)
. "$PSScriptRoot/common.ps1"
$lock = Read-Lock
$version = (Get-Content "$WorkDir/source-lock.json" -Raw | ConvertFrom-Json).version
$prefix = "$WorkDir/deps/arm64-native"
$payload = "$WorkDir/payload"
$msiSources = "$WorkDir/msi-sources"
$output = "$WorkDir/output"
New-Item -ItemType Directory -Force $payload, $msiSources, $output | Out-Null
Get-ChildItem "$WorkDir/stage/bin" | Where-Object Extension -ne '.pdb' | Copy-Item -Destination $payload -Recurse
Copy-Item "$WorkDir/stage/i18n" $payload -Recurse
$exclude = @(Get-ChildItem "$WorkDir/stage" -Recurse -Filter sync-exclude.lst)
if ($exclude.Count -ne 1) { throw 'Expected exactly one installed sync-exclude.lst.' }
Copy-Item $exclude[0].FullName "$payload/sync-exclude.lst"
Copy-Item "$WorkDir/desktop/admin/win/nsi/qt.conf" $payload
Copy-Item "$WorkDir/client-build/src/gui/Nextcloud.ico" $payload
Copy-Item "$prefix/bin/*.dll" $payload
Copy-Item "$prefix/share" "$payload/licenses/dependencies" -Recurse
Copy-Item "$WorkDir/desktop/LICENSE*" "$payload/licenses/" -Recurse
Copy-Item "$WorkDir/desktop/COPYING*" "$payload/licenses/"
Copy-Item "$WorkDir/libp11/COPYING" "$payload/licenses/libp11-COPYING"

# App-local Microsoft CRTs from the installed, serviced compiler distribution.
$crt = @(Get-ChildItem "$env:VCToolsRedistDir/arm64" -Directory -Filter 'Microsoft.VC*.CRT')
if ($crt.Count -ne 1) { throw 'Cannot uniquely locate ARM64 MSVC runtime.' }
$qtBin = "$prefix/tools/Qt6/bin"
# windeployqt classifies qt6keychain as a Qt DLL; expose its location temporarily
# in the private work tree, with no edits to a system Qt installation.
Copy-Item "$prefix/bin/qt6keychain.dll" "$qtBin/qt6keychain.dll"
Invoke-Checked "$qtBin/windeployqt.exe" @('--release','--no-compiler-runtime','--qmldir',"$WorkDir/desktop/src",
    "$payload/nextcloud.exe","$payload/nextcloudcmd.exe","$payload/CfApiShellExtensions.dll")
# windeployqt intentionally deploys only qwindows by default. The installed
# client smoke test uses offscreen rendering, so deploy that source-built backend
# explicitly too; normal desktop startup continues to use qwindows.
New-Item -ItemType Directory -Force "$payload/platforms" | Out-Null
Copy-Item "$prefix/Qt6/plugins/platforms/qoffscreen.dll" "$payload/platforms/"
# Deployment sometimes omits dynamically discovered TLS backends.
New-Item -ItemType Directory -Force "$payload/tls" | Out-Null
Copy-Item "$prefix/Qt6/plugins/tls/*.dll" "$payload/tls/"
# Copy the reviewed compiler runtimes last so deployment cannot replace them.
Copy-Item "$($crt[0].FullName)/*.dll" $payload -Force
# Recent ARM64 CRT directories also contain an x64 compatibility component.
# Omit only that exact, Microsoft-signed file, and only if no shipped PE refers
# to it. The independent audit still rejects every x64 image/missing import.
$compatibilityCrt = "$($crt[0].FullName)/vcruntime140_1.dll"
if (Test-Path $compatibilityCrt) {
    $signature = Get-AuthenticodeSignature $compatibilityCrt
    if ($signature.Status -ne 'Valid' -or $signature.SignerCertificate.Subject -notmatch 'O=Microsoft Corporation(?:,|$)') {
        throw 'Invalid Microsoft compatibility CRT signature.'
    }
    Invoke-Checked python @("$PSScriptRoot/prune-unused-crt.py",$payload,$compatibilityCrt,
        '--output',"$WorkDir/logs/crt-selection.json")
}
Copy-Item "$WorkDir/stage/msi/*" $msiSources -Recurse

# Convert a scratch copy of official WiX v3 authoring. Keep application identity,
# upgrade codes, registry operations, COM registrations and custom actions.
$ncPath = "$msiSources/Nextcloud.wxs"
$nc = Get-Content $ncPath -Raw
$nc = $nc.Replace('Name="$(var.AppName)" Manufacturer=', 'Name="$(var.AppName) (Unofficial ARM64)" Manufacturer=')
$nc = $nc.Replace('$(var.PlatformProgramFilesFolder)', 'ProgramFiles64Folder')
$nc = $nc.Replace('Win64="$(var.PlatformWin64)"','Win64="yes"')
$nc = $nc.Replace('<DirectoryRef Id="TARGETDIR">','<DirectoryRef Id="INSTALLDIR">')
$nc = $nc.Replace('InstallerVersion="300"','InstallerVersion="500"')
$nc = $nc.Replace('<Property Id="SKIPAUTOUPDATE" Value="0"','<Property Id="SKIPAUTOUPDATE" Value="1"')
$nc | Set-Content $ncPath -Encoding utf8
$shellPath = "$msiSources/WinShellExt.wxs"
(Get-Content $shellPath -Raw).Replace('Win64="$(var.PlatformWin64)"','Win64="yes"') | Set-Content $shellPath -Encoding utf8
$wix = "$WorkDir/wix-cli/wix.exe"
$env:DOTNET_ROLL_FORWARD = 'Major'
foreach ($file in Get-ChildItem $msiSources -File | Where-Object Extension -in '.wxs','.wxi','.wxl') {
    $conversion = & $wix convert $file.FullName 2>&1
    $exit = $LASTEXITCODE
    $conversion | Write-Host
    # WiX convert returns the number of changes, not a conventional zero status.
    if ($exit -lt 0 -or "$conversion" -match '(?i)error\s+WIX|Unhandled exception') { throw "WiX conversion failed: $($file.Name)" }
    [xml]$converted = Get-Content $file.FullName -Raw
    if ($converted.DocumentElement.NamespaceURI -ne 'http://wixtoolset.org/schemas/v4/wxs') { throw 'WiX conversion produced wrong schema.' }
}
$nc = Get-Content $ncPath -Raw
$nc = $nc.Replace('Wix4UtilCA_X86','Wix4UtilCA_A64').Replace('Wix4UtilCA_X64','Wix4UtilCA_A64').Replace('BinaryRef="WixCA"','BinaryRef="Wix4UtilCA_A64"')
if ($nc -match 'perUserOrMachine|ALLUSERS"\s+Value="2"') { throw 'Installer scope changed upstream; review conversion.' }
$nc | Set-Content $ncPath -Encoding utf8
@'
<Wix xmlns="http://wixtoolset.org/schemas/v4/wxs">
  <?include OEM.wxi?>
  <Fragment><ComponentGroup Id="ClientFiles" Directory="INSTALLDIR">
    <Component Id="MainExecutableComponent" Guid="*" Bitness="always64">
      <File Id="MainExecutable" Source="$(var.HarvestAppDir)\$(var.AppExe)" KeyPath="yes" />
    </Component>
    <Files Include="$(var.HarvestAppDir)\**">
      <Exclude Files="$(var.HarvestAppDir)\$(var.AppExe)" />
      <Exclude Files="$(var.HarvestAppDir)\NCContextMenu.dll" />
      <Exclude Files="$(var.HarvestAppDir)\NCOverlays.dll" />
    </Files>
  </ComponentGroup></Fragment>
</Wix>
'@ | Set-Content "$msiSources/collect.wxs"
$msi = "$output/Nextcloud-$version-Unofficial-arm64.msi"
Push-Location $msiSources
try {
    Invoke-Checked $wix @('build','-arch','arm64',
        '-ext',"$WorkDir/wix-packages/wixtoolset.ui.wixext/wixext5/WixToolset.UI.wixext.dll",
        '-ext',"$WorkDir/wix-packages/wixtoolset.util.wixext/wixext5/WixToolset.Util.wixext.dll",
        '-d','codepage=1252','-d',"ProductCode={$([guid]::NewGuid().ToString().ToUpperInvariant())}",
        '-d','Platform=arm64','-d',"HarvestAppDir=$payload",'-culture','en-us','-sw1076','-o',$msi,
        'NCMsiHelper.wxs','WinShellExt.wxs','collect.wxs','Nextcloud.wxs','RegistryCleanupCustomAction.wxs')
} finally { Pop-Location }
