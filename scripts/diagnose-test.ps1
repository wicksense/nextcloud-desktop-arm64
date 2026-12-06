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
Invoke-Checked python @("$PSScriptRoot/pe_audit.py","$logs/installer-helper",'--system-dir',"$env:SystemRoot/System32",'--require-mitigations',
    '--output',"$logs/installer-helper-audit.json")
Assert-StandaloneInstallerRuntime -AuditPath "$logs/installer-helper-audit.json"
$helperAudit = @(Get-Content "$logs/installer-helper-audit.json" -Raw | ConvertFrom-Json)
if ($helperAudit.Count -ne 1 -or $helperAudit[0].exceptions.languageHandlerRecords -lt 1 -or
    !$helperAudit[0].cfgMetadata.instrumented -or !$helperAudit[0].cfgMetadata.checkPointerPresent) {
    throw 'Installer helper lacks exception or CFG instrumentation metadata.'
}

$bin = "$WorkDir/client-build/bin"
$env:PATH = "$bin;$env:PATH"
# This existing diagnostic target retains every original test. Add a fixed,
# public-input case to reproduce the legacy-IV collision without relying on RNG.
# Only the test translation unit changes; the application parser is unmodified.
if ($TestName -eq 'ClientSideEncryptionTest' -and $env:NC_LEGACY_CIPHER_PROBE -eq 'true') {
    $testSource = "$WorkDir/desktop/test/testclientsideencryption.cpp"
    $original = [IO.File]::ReadAllBytes($testSource)
    $text = [IO.File]::ReadAllText($testSource)
    $marker = 'private Q_SLOTS:'
    if (($text.Split($marker, [StringSplitOptions]::None).Count - 1) -ne 1) {
        throw 'Expected exactly one original QtTest slot section for the synthetic legacy diagnostic.'
    }
    $fixture = @'
private Q_SLOTS:
    void syntheticLegacyIvDelimiterCollision()
    {
        // Public synthetic values, never production credentials. A correctly
        // sized key also avoids the original fixture's three-byte AES key.
        const auto key = QByteArray::fromHex("000102030405060708090a0b0c0d0e0f");
        const auto modern = QByteArrayLiteral("sxd89tCx6vV1zkStTSwAx+kD2hk=|AAECAwQFBgcICQoLDA0OfA==");
        const auto expected = QByteArrayLiteral("bar");
        QCOMPARE(EncryptionHelper::decryptStringSymmetric(key, modern), expected);
        const auto legacy = convertToOldStorageFormat(modern);
        QCOMPARE(legacy, QByteArrayLiteral("sxd89tCx6vV1zkStTSwAx+kD2hk=fA==AAECAwQFBgcICQoLDA0OfA=="));
        // This assertion must FAIL on the original parser. A successful random
        // rerun must never be treated as a fix or override a failed test gate.
        QCOMPARE(EncryptionHelper::decryptStringSymmetric(key, legacy), expected);
    }
'@
    $instrumented = $text.Replace($marker, $fixture)
    [IO.File]::WriteAllText("$logs/$TestName.synthetic-source.cpp", $instrumented)
    Write-Host 'Diagnostic only: adding a synthetic legacy-IV case; all original tests remain. No application source is changed.'
    try {
        [IO.File]::WriteAllText($testSource, $instrumented)
        Invoke-Checked cmake @('--build',"$WorkDir/client-build",'--target',$TestName,
            '--parallel',$env:CMAKE_BUILD_PARALLEL_LEVEL)
    } finally {
        [IO.File]::WriteAllBytes($testSource, $original)
    }
}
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
