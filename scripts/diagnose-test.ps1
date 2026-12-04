# SPDX-License-Identifier: GPL-2.0-or-later
[CmdletBinding()]
param([Parameter(Mandatory)][string]$WorkDir,
      [Parameter(Mandatory)][ValidatePattern('^[A-Za-z][A-Za-z0-9_]*Test$')][string]$TestName)
. "$PSScriptRoot/common.ps1"
$logs = "$WorkDir/logs"
@{ timeZone = (Get-TimeZone | Select-Object Id, BaseUtcOffset, SupportsDaylightSavingTime)
   culture = (Get-Culture).Name; uiCulture = (Get-UICulture).Name
   tzEnvironment = $env:TZ; utcNow = [DateTime]::UtcNow.ToString('o')
   test = $TestName } | ConvertTo-Json -Depth 4 | Set-Content "$logs/test-environment.json"
Get-Content "$logs/test-environment.json" | Write-Host

$helpers = @(Get-ChildItem "$WorkDir/client-build" -Recurse -Filter 'NCMsiHelper64.dll')
if ($helpers.Count -ne 1) { throw 'Expected one compiled native MSI helper.' }
New-Item -ItemType Directory -Force "$logs/installer-helper" | Out-Null
Copy-Item $helpers[0].FullName "$logs/installer-helper/"
Invoke-Checked python @("$PSScriptRoot/pe_audit.py","$logs/installer-helper",'--system-dir',"$env:SystemRoot/System32",
    '--output',"$logs/installer-helper-audit.json")
Assert-StandaloneInstallerRuntime -AuditPath "$logs/installer-helper-audit.json"

$bin = "$WorkDir/client-build/bin"
$env:PATH = "$bin;$env:PATH"
$report = "$logs/$TestName.qtest.txt"
# Explicit file output retains assertions even if Qt's GUI console is detached.
$process = Start-Process "$bin/$TestName.exe" -WorkingDirectory $bin -ArgumentList "-o `"$report,txt`" -v2" `
    -PassThru -NoNewWindow -RedirectStandardOutput "$logs/$TestName.stdout.log" -RedirectStandardError "$logs/$TestName.stderr.log"
if (!$process.WaitForExit(300000)) { $process.Kill(); $process.WaitForExit(); throw 'Diagnostic test exceeded five minutes.' }
$code = $process.ExitCode
foreach ($file in @($report,"$logs/$TestName.stdout.log","$logs/$TestName.stderr.log")) {
    if (Test-Path $file) { Get-Content $file | Write-Host }
}
@{ test = $TestName; exitCode = $code } | ConvertTo-Json | Set-Content "$logs/diagnostic-result.json"
if ($code -ne 0) { throw "Original upstream test failed: $TestName, exit $code. See its explicit QtTest log." }
