# SPDX-License-Identifier: GPL-2.0-or-later
[CmdletBinding()]
param([Parameter(Mandatory)][string]$WorkDir)
. "$PSScriptRoot/common.ps1"
$source = Get-Content "$WorkDir/source-lock.json" -Raw | ConvertFrom-Json
$installerPolicy = Get-Content "$script:ProjectRoot/config/installer.json" -Raw | ConvertFrom-Json
$payload = "$WorkDir/payload"
$output = "$WorkDir/output"
$msis = @(Get-ChildItem $output -Filter '*.msi')
if ($msis.Count -ne 1) { throw 'Expected exactly one MSI.' }
$msi = $msis[0].FullName
foreach ($path in @('nextcloud.exe','nextcloudcmd.exe','nextcloudsync.dll','nextcloud_csync.dll',
    'NCContextMenu.dll','NCOverlays.dll','CfApiShellExtensions.dll','platforms/qwindows.dll',
    'platforms/qoffscreen.dll','tls/qopensslbackend.dll','sync-exclude.lst','qt.conf','i18n/client_de.qm','translations/qtbase_de.qm')) {
    if (!(Test-Path "$payload/$path")) { throw "Missing runtime component: $path" }
}
if (!(Get-ChildItem $payload -Recurse -Filter '*sync_vfs_cfapi.dll')) { throw 'CfApi VFS plugin missing.' }
& "$PSScriptRoot/deploy-qt-translations.ps1" -WorkDir $WorkDir -Verify
$config = Get-Content "$WorkDir/client-build/CMakeCache.txt" -Raw
foreach ($pattern in @('BUILD_UPDATER:[^=]+=OFF','BUILD_SHELL_INTEGRATION:BOOL=ON','BUILD_TESTING:BOOL=ON','TOKEN_AUTH_ONLY:BOOL=OFF')) {
    if ($config -notmatch $pattern) { throw "Required build policy missing: $pattern" }
}
# Qt's public ConfigVersion file delegates to ConfigVersionImpl; it contains no
# literal version. Check the exact generated version and the actual shipped DLL.
$expectedQt = [version](Read-Lock).qt.version
$qtConfig = Get-Content "$WorkDir/deps/arm64-native/share/Qt6Core/Qt6CoreConfigVersionImpl.cmake" -Raw
$declaredQt = [regex]::Match($qtConfig, '(?m)^set\(PACKAGE_VERSION "([0-9]+\.[0-9]+\.[0-9]+)"\)\r?$')
if (!$declaredQt.Success -or [version]$declaredQt.Groups[1].Value -ne $expectedQt) {
    throw 'Wrong Qt package version.'
}
$qtDll = [Diagnostics.FileVersionInfo]::GetVersionInfo("$payload/Qt6Core.dll")
if ($qtDll.FileMajorPart -ne $expectedQt.Major -or $qtDll.FileMinorPart -ne $expectedQt.Minor -or
    $qtDll.FileBuildPart -ne $expectedQt.Build -or $qtDll.ProductMajorPart -ne $expectedQt.Major -or
    $qtDll.ProductMinorPart -ne $expectedQt.Minor -or $qtDll.ProductBuildPart -ne $expectedQt.Build) {
    throw "Wrong shipped Qt runtime version: $($qtDll.FileVersion) / $($qtDll.ProductVersion)"
}
@{ expected = $expectedQt.ToString(); fileVersion = $qtDll.FileVersion; productVersion = $qtDll.ProductVersion } |
    ConvertTo-Json | Set-Content "$output/qt-version.json"

# ARM64X is permitted only for the exact Microsoft-signed CRT files distributed
# with the compiler; every other EXE/DLL must be pure AA64.
$arm64x = @()
foreach ($dll in Get-ChildItem $payload -File -Filter '*.dll') {
    if ($dll.Name -match '^(msvcp140.*|vcruntime140.*|concrt140|vccorlib140)\.dll$') {
        $sig = Get-AuthenticodeSignature $dll.FullName
        if ($sig.Status -ne 'Valid' -or $sig.SignerCertificate.Subject -notmatch 'O=Microsoft Corporation(?:,|$)') {
            throw "Invalid Microsoft CRT signature: $($dll.Name)"
        }
        $arm64x += @('--allow-arm64x', $dll.Name)
    }
}
Invoke-Checked python (@("$PSScriptRoot/pe_audit.py",$payload,'--system-dir',"$env:SystemRoot/System32",
    '--require-mitigations','--require-cxx-unwind','nextcloud.exe',
    '--require-cxx-unwind','nextcloudsync.dll','--require-cxx-unwind','nextcloud_csync.dll',
    '--require-cxx-unwind','NCContextMenu.dll','--require-cxx-unwind','NCOverlays.dll',
    '--require-cxx-unwind','CfApiShellExtensions.dll','--output',"$output/pe-audit.json") + $arm64x)
Copy-Item "$WorkDir/logs/application-compiler-configuration.json", "$WorkDir/logs/icon-tool-compiler-configuration.json",
    "$WorkDir/logs/compiler-probe-configuration.json", "$WorkDir/logs/compiler-probe-pe.json",
    "$WorkDir/logs/compiler-unwinding.log" $output
$version = [Diagnostics.FileVersionInfo]::GetVersionInfo("$payload/nextcloud.exe").ProductVersion
if ($version -notmatch "^$([regex]::Escape($source.version))(\D|$)") { throw "Unexpected executable version: $version" }

Add-Type -Path "$PSScriptRoot/MsiInspection.cs"
$db = [MsiInspection]::new($msi)
try {
    if ($db.Template() -cnotmatch '^Arm64;') { throw 'MSI does not target Arm64.' }
    $properties = @{}
    foreach ($row in $db.Rows('SELECT `Property`, `Value` FROM `Property`',2)) { $properties[$row[0]] = $row[1] }
    if ($properties.ProductName -notmatch 'Unofficial ARM64' -or $properties.ALLUSERS -ne '1' -or
        $properties.SKIPAUTOUPDATE -ne '1' -or $properties.Manufacturer -cne $installerPolicy.manufacturer -or
        $properties.UpgradeCode -ine $installerPolicy.upgradeCode) { throw 'MSI identity, machine scope or update policy mismatch.' }
    if ($db.MinimumInstallerVersion() -lt 500) { throw 'Unexpected minimum Windows Installer version.' }
    $directories = @($db.Rows('SELECT `Directory`, `DefaultDir` FROM `Directory`',2))
    if (@($directories | Where-Object { $_[0] -ceq 'INSTALLDIR' -and ($_[1].Split(':')[0].Split('|')[-1]) -ceq $installerPolicy.installDirectory }).Count -ne 1) {
        throw 'Unexpected default installation directory.'
    }
    $upgrades = @($db.Rows('SELECT `UpgradeCode`, `Attributes`, `ActionProperty` FROM `Upgrade`',3))
    $official = @($upgrades | Where-Object { $_[0] -ieq $installerPolicy.officialUpgradeCode })
    if ($official.Count -ne 1 -or ([int]$official[0][1] -band 2) -eq 0 -or $official[0][2] -cne 'NC_OFFICIAL_MSI_FOUND') {
        throw 'Official installation must be detected without removal.'
    }
    $conditions = @($db.Rows('SELECT `Condition`, `Description` FROM `LaunchCondition`',2))
    if (@($conditions | Where-Object { $_[0] -ceq 'Installed OR NOT (NC_OFFICIAL_MSI_FOUND OR NSIS_UNINSTALLEXE)' }).Count -ne 1) {
        throw 'Explicit migration guard is missing.'
    }
    @{ minimumInstallerVersion = $db.MinimumInstallerVersion(); directories = $directories; upgrades = $upgrades; conditions = $conditions } |
        ConvertTo-Json -Depth 5 | Set-Content "$output/msi-upgrade-policy.json"
    $msiVersion = [version]$properties.ProductVersion
    $expectedVersion = [version]$source.version
    if ($msiVersion.Major -ne $expectedVersion.Major -or $msiVersion.Minor -ne $expectedVersion.Minor -or
        $msiVersion.Build -ne $expectedVersion.Build -or $msiVersion.Revision -notin -1,0) { throw 'MSI version mismatch.' }
    $db.ExtractBinaries("$WorkDir/msi-binaries")
    foreach ($f in Get-ChildItem "$WorkDir/msi-binaries" -File) {
        $bytes = [IO.File]::ReadAllBytes($f.FullName)
        if ($bytes.Length -gt 2 -and $bytes[0] -eq 77 -and $bytes[1] -eq 90) { Move-Item $f.FullName "$($f.FullName).dll" }
    }
    if (!(Test-Path "$WorkDir/msi-binaries/NCMsiHelper.bin.dll")) { throw 'Native MSI helper not embedded.' }
    Invoke-Checked python @("$PSScriptRoot/pe_audit.py","$WorkDir/msi-binaries",'--system-dir',"$env:SystemRoot/System32",'--require-mitigations','--output',"$output/msi-binary-audit.json")
    # CI has Visual C++ installed; a clean laptop may not. Custom actions load
    # before app-local runtimes are deployed and must follow upstream's static
    # CRT intent rather than accidentally relying on the build runner's CRT.
    Assert-StandaloneInstallerRuntime -AuditPath "$output/msi-binary-audit.json"
    $helperAudit = @(Get-Content "$output/msi-binary-audit.json" -Raw | ConvertFrom-Json | Where-Object {
        $_.path -ceq 'NCMsiHelper.bin.dll'
    })
    if ($helperAudit.Count -ne 1 -or $helperAudit[0].exceptions.languageHandlerRecords -lt 1 -or
        !$helperAudit[0].cfgMetadata.instrumented -or !$helperAudit[0].cfgMetadata.checkPointerPresent) {
        throw 'Embedded installer helper lacks exception or CFG instrumentation metadata.'
    }
    $properties | ConvertTo-Json | Set-Content "$output/msi-properties.json"
} finally { $db.Dispose() }

function Invoke-Msi([string]$Arguments) {
    $process = Start-Process "$env:SystemRoot/System32/msiexec.exe" -ArgumentList $Arguments -PassThru
    if (!$process.WaitForExit(300000)) { $process.Kill(); throw 'msiexec timed out after five minutes.' }
    if ($process.ExitCode -notin 0,3010) { throw "msiexec failed: $($process.ExitCode). See MSI logs." }
}

# Administrative extraction exercises the actual cabinet, then compares every
# harvested file byte-for-byte. No application install custom actions run here.
$extractTarget = [IO.Path]::GetFullPath("$WorkDir/extracted")
Invoke-Msi "/a `"$msi`" /qn TARGETDIR=`"$extractTarget`" /l*v `"$WorkDir/logs/msi-extract.log`""
$exe = @(Get-ChildItem $extractTarget -Recurse -Filter nextcloud.exe)
if ($exe.Count -ne 1) { throw 'MSI cabinet extraction did not contain the client.' }
$extracted = $exe[0].Directory.FullName
foreach ($f in Get-ChildItem $payload -File -Recurse) {
    $relative = [IO.Path]::GetRelativePath($payload,$f.FullName)
    $installedFile = Join-Path $extracted $relative
    if (!(Test-Path $installedFile) -or (Get-FileHash $f.FullName).Hash -ne (Get-FileHash $installedFile).Hash) {
        throw "MSI payload mismatch: $relative"
    }
}

# Run only on disposable CI runners or an explicitly disposable test VM.
$installed = [IO.Path]::GetFullPath((Join-Path $env:ProgramFiles $installerPolicy.installDirectory))
if (Test-Path $installed) { throw 'A disposable runner with no existing installation is required.' }
$installAttempted = $false
$savedPath = $env:PATH
$depsHidden = $false
try {
    $installAttempted = $true
    Invoke-Msi "/i `"$msi`" /qn /l*v `"$WorkDir/logs/msi-install.log`""
    if (!(Test-Path "$installed/nextcloud.exe")) { throw 'MSI did not install to the requested directory.' }
    # Make compiled-in dependency prefixes unavailable during the installed test.
    # Clearing PATH alone could still let Qt load plugins from its build prefix.
    Move-Item "$WorkDir/deps" "$WorkDir/deps-unavailable-during-smoke"
    $depsHidden = $true
    $env:PATH = "$env:SystemRoot/System32;$env:SystemRoot"
    foreach ($key in @('QT_PLUGIN_PATH','QML_IMPORT_PATH','QML2_IMPORT_PATH')) { Remove-Item "Env:$key" -ErrorAction SilentlyContinue }
    $env:QT_QPA_PLATFORM = 'offscreen'
    $env:QT_QUICK_BACKEND = 'software'
    # The GUI executable's --version opens a message box on Windows. The console
    # client prints its version; GUI identity is checked from its PE resource above.
    $proc = Start-Process "$installed/nextcloudcmd.exe" -ArgumentList '--version' -PassThru -NoNewWindow -RedirectStandardOutput "$WorkDir/logs/version.txt" -RedirectStandardError "$WorkDir/logs/version-error.txt"
    if (!$proc.WaitForExit(30000)) { $proc.Kill(); throw 'Client version probe timed out.' }
    if ($proc.ExitCode -ne 0 -or (Get-Content "$WorkDir/logs/version.txt" -Raw) -notmatch [regex]::Escape($source.version)) { throw 'Installed client loader/version probe failed.' }
    $gui = Start-Process "$installed/nextcloud.exe" -ArgumentList "--confdir `"$WorkDir/smoke-profile`" --logfile `"$WorkDir/logs/startup.log`" --logflush" -PassThru -NoNewWindow `
        -RedirectStandardOutput "$WorkDir/logs/startup-stdout.log" -RedirectStandardError "$WorkDir/logs/startup-stderr.log"
    $quit = $null
    try {
        Start-Sleep -Seconds 10
        if ($gui.HasExited) { throw "GUI startup exited early: $($gui.ExitCode)" }
        if (!(Test-Path "$WorkDir/logs/startup.log")) { throw 'GUI never initialized its startup log; inspect startup-stderr.log.' }
        $startup = Get-Content "$WorkDir/logs/startup.log" -Raw
        if ($startup -notmatch 'platform:\s+"?offscreen"?' -or $startup -notmatch [regex]::Escape($source.version)) {
            throw 'GUI startup log did not confirm the expected version and offscreen platform.'
        }
        # Upstream forwards --quit to the existing instance. Its normal exit
        # proves that the primary Qt event loop processed the IPC command.
        $quit = Start-Process "$installed/nextcloud.exe" -ArgumentList "--confdir `"$WorkDir/smoke-profile`" --quit" -PassThru -NoNewWindow `
            -RedirectStandardOutput "$WorkDir/logs/quit-stdout.log" -RedirectStandardError "$WorkDir/logs/quit-stderr.log"
        if (!$quit.WaitForExit(30000) -or $quit.ExitCode -ne 0) { throw 'Secondary instance could not send the quit command.' }
        if (!$gui.WaitForExit(30000) -or $gui.ExitCode -ne 0) { throw 'Primary GUI did not process IPC quit and exit normally.' }
    } finally {
        if ($quit -and !$quit.HasExited) { $quit.Kill(); $quit.WaitForExit() }
        if (!$gui.HasExited) { $gui.Kill(); $gui.WaitForExit() }
    }
} finally {
    if ($depsHidden) { Move-Item "$WorkDir/deps-unavailable-during-smoke" "$WorkDir/deps" }
    $env:PATH = $savedPath
    if ($installAttempted) { Invoke-Msi "/x $($properties.ProductCode) /qn /l*v `"$WorkDir/logs/msi-uninstall.log`"" }
}
@{ architecture = 'passed'; imports = 'passed'; version = 'passed'; cabinet = 'passed';
    install = 'passed'; startupOffscreen = 'passed'; uninstall = 'passed';
    startupEvidence = 'startup log plus graceful IPC quit'; defaultProgramFilesInstall = 'passed'; explicitMigrationPolicy = 'passed';
    physicalDevice = 'not performed'; liveSync = 'not performed' } | ConvertTo-Json | Set-Content "$output/verification.json"
