# SPDX-License-Identifier: GPL-2.0-or-later
$ErrorActionPreference = 'Stop'
$failed = $false
foreach ($file in Get-ChildItem $PSScriptRoot -Filter '*.ps1') {
    $errors = $null
    $tokens = $null
    $null = [Management.Automation.Language.Parser]::ParseFile($file.FullName, [ref]$tokens, [ref]$errors)
    if ($errors) { $failed = $true; $errors | Format-List }
}
Add-Type -Path "$PSScriptRoot/MsiInspection.cs"
if ($failed) { throw 'PowerShell syntax validation failed.' }
# Exercise the real selectors without network, vcpkg or native compilation.
$script:ProjectRoot = Split-Path $PSScriptRoot -Parent
. "$PSScriptRoot/dependencies.ps1"
$phases = @{}
foreach ($phase in @('base','icons','qml','remainder','full')) {
    $phases[$phase] = Get-DependencyManifest -Phase $phase
}
function Get-RootNames($Manifest) {
    return @($Manifest.dependencies | ForEach-Object { if ($_ -is [string]) { $_ } else { $_.name } })
}
$all = @(Get-RootNames $phases.full | Sort-Object -Unique)
$qml = @(Get-RootNames $phases.qml)
$remainder = @(Get-RootNames $phases.remainder)
$cached = @(Get-RootNames $phases.icons)
$union = @(@($qml + $remainder) | Sort-Object -Unique)
if (Compare-Object $all $union) { throw 'Parallel phases lose or introduce dependency roots.' }
if (@($qml | Where-Object { $_ -in $remainder -and $_ -notin $cached }).Count) {
    throw 'Parallel phases would compile the same new root twice.'
}
if ('qt5compat' -notin $qml -or 'qttools' -notin $remainder -or 'qttranslations' -notin $remainder) {
    throw 'QML-dependent Qt5Compat and independent translation/tool roots are misassigned.'
}
$base = $phases.full.dependencies | Where-Object { $_ -isnot [string] -and $_.name -eq 'qtbase' }
foreach ($phase in $phases.Keys) {
    $selected = $phases[$phase].dependencies | Where-Object { $_ -isnot [string] -and $_.name -eq 'qtbase' }
    if (($selected | ConvertTo-Json -Depth 20 -Compress) -cne ($base | ConvertTo-Json -Depth 20 -Compress)) {
        throw "Qt Base features changed in $phase; this could invalidate its verified ABI."
    }
    foreach ($dependency in $phases[$phase].dependencies) {
        $name = if ($dependency -is [string]) { $dependency } else { $dependency.name }
        $original = $phases.full.dependencies | Where-Object {
            $originalName = if ($_ -is [string]) { $_ } else { $_.name }
            $originalName -eq $name
        }
        if (($dependency | ConvertTo-Json -Depth 20 -Compress) -cne ($original | ConvertTo-Json -Depth 20 -Compress)) {
            throw "Dependency features/defaults changed for $name in $phase."
        }
    }
}
Write-Host 'Dependency phase partition preserves all roots/features and the Qt Base ABI inputs.'
# Exercise the actual script and actual manifest paths/hashes in an isolated
# fixture. Application is tested separately against pinned upstream source; here
# validation-only targets keep filename tests independent of that source checkout.
$patchFixture = Join-Path ([IO.Path]::GetTempPath()) ('nc-patch-validation-' + [Guid]::NewGuid().ToString('N'))
try {
    New-Item -ItemType Directory -Force "$patchFixture/scripts", "$patchFixture/source" | Out-Null
    Copy-Item "$PSScriptRoot/apply-patches.ps1", "$PSScriptRoot/common.ps1" "$patchFixture/scripts/"
    & git -C "$patchFixture/source" init --quiet
    if ($LASTEXITCODE -ne 0) { throw 'Cannot initialize patch validation fixture.' }
    $actualManifest = Get-Content "$script:ProjectRoot/patches/manifest.json" -Raw | ConvertFrom-Json
    foreach ($patch in $actualManifest.patches) {
        $destination = Join-Path $patchFixture $patch.path
        New-Item -ItemType Directory -Force (Split-Path $destination -Parent) | Out-Null
        Copy-Item (Join-Path $script:ProjectRoot $patch.path) $destination
        $patch.target = 'validation-only'
    }
    $actualManifest | ConvertTo-Json -Depth 10 | Set-Content "$patchFixture/patches/manifest.json"
    & "$patchFixture/scripts/apply-patches.ps1" -SourceDir "$patchFixture/source"
    $rejected = @(
        '../patches/dependencies/CVE-2026-116337-qtbase-6.11-0001.patch',
        '/patches/dependencies/CVE-2026-116337-qtbase-6.11-0001.patch',
        'C:/patches/dependencies/CVE-2026-116337-qtbase-6.11-0001.patch',
        'patches/dependencies/../CVE-2026-116337-qtbase-6.11-0001.patch',
        'patches/dependencies/CVE-2026-116337-qtbase-6.11/0001.patch',
        'patches/dependencies/CVE-2026-116337-qtbase-6..11-0001.patch',
        'patches/dependencies/CVE-2026-116337-qtbase-6.11-0001.patch:stream',
        'patches\dependencies\CVE-2026-116337-qtbase-6.11-0001.patch',
        'patches/nextcloud/CVE-2026-116337-qtbase-6.11-0001.patch',
        'patches/dependencies/cve-2026-116337-qtbase-6.11-0001.patch',
        'patches/dependencies/CVE-2026-116337-Qtbase-6.11-0001.patch',
        'patches/dependencies/CVE-2026-116337-qtbase-6.11-001.patch',
        'patches/nextcloud/0001-Uppercase.patch',
        "patches/dependencies/CVE-2026-116337-qtbase-6.11-0001.patch`n"
    )
    foreach ($name in $rejected) {
        @{ patches = @(@{path=$name; target='validation-only'; sha256=('0' * 64)}) } |
            ConvertTo-Json -Depth 10 | Set-Content "$patchFixture/patches/manifest.json"
        $failure = $null
        try { & "$patchFixture/scripts/apply-patches.ps1" -SourceDir "$patchFixture/source" }
        catch { $failure = $_.Exception.Message }
        if ($failure -cne 'Invalid patch path.') { throw "Unsafe patch path was not rejected: $name ($failure)" }
    }
    foreach ($patch in $actualManifest.patches) {
        # Every accepted actual filename must still require its exact SHA-256.
        @{ patches = @(@{path=$patch.path; target='validation-only'; sha256=('0' * 64)}) } |
            ConvertTo-Json -Depth 10 | Set-Content "$patchFixture/patches/manifest.json"
        $failure = $null
        try { & "$patchFixture/scripts/apply-patches.ps1" -SourceDir "$patchFixture/source" }
        catch { $failure = $_.Exception.Message }
        if ($failure -notlike 'Patch checksum mismatch: *') { throw "Patch hash was not enforced: $($patch.path) ($failure)" }
    }
    Write-Host "Actual patch script accepted all $($actualManifest.patches.Count) manifest paths/hashes, rejected $($rejected.Count) unsafe names and rejected every altered hash."
}
finally {
    Remove-Item -LiteralPath $patchFixture -Recurse -Force -ErrorAction SilentlyContinue
}
Write-Host 'PowerShell parsed; MSI inspection helper compiled. Windows execution is still required.'
# Execute the real argument-extraction statements locally, so a parser error in
# the native compiler probe is caught before a runner or dependencies are used.
& {
    $probeTokens = $null; $probeErrors = $null
    $probeAst = [Management.Automation.Language.Parser]::ParseFile(
        "$PSScriptRoot/test-compiler-configuration.ps1", [ref]$probeTokens, [ref]$probeErrors)
    $ast = [Management.Automation.Language.Parser]::ParseFile(
        "$PSScriptRoot/build-arm64.ps1", [ref]$probeTokens, [ref]$probeErrors)
    foreach ($name in @('$arguments', '$hardening')) {
        $assignment = $probeAst.Find({ param($node)
            $node -is [Management.Automation.Language.AssignmentStatementAst] -and
            $node.Left.Extent.Text -ceq $name
        }, $true)
        if (!$assignment) { throw 'Cannot locate the production compiler argument extractor.' }
        . ([scriptblock]::Create($assignment.Extent.Text))
    }
    if ($hardening.Count -ne 5 -or @($hardening | Where-Object { $_ -cnotmatch '_FLAGS_INIT=/guard:cf$' }).Count) {
        throw 'Compiler probe did not extract all five actual application INIT fragments.'
    }
    Write-Host 'Production compiler argument parser extracted all five INIT fragments; cached flag overrides are absent.'
}
# Execute the real opt-in instrumentation block locally, without a Windows
# compiler. Both successful and failed compilation must restore original bytes.
$diagnosticTokens = $null
$diagnosticErrors = $null
$diagnosticAst = [Management.Automation.Language.Parser]::ParseFile(
    "$PSScriptRoot/diagnose-test.ps1", [ref]$diagnosticTokens, [ref]$diagnosticErrors)
$legacyProbe = $diagnosticAst.Find({ param($node)
    $node -is [Management.Automation.Language.IfStatementAst] -and
    $node.Extent.Text.StartsWith("if (`$TestName -eq 'ClientSideEncryptionTest' -and")
}, $true)
if (!$legacyProbe) { throw 'Cannot locate the production opt-in legacy diagnostic.' }
$probeFixture = Join-Path ([IO.Path]::GetTempPath()) ('nc-legacy-probe-' + [Guid]::NewGuid().ToString('N'))
$savedLegacyProbe = $env:NC_LEGACY_CIPHER_PROBE
try {
    & {
        $WorkDir = $probeFixture
        $logs = "$WorkDir/logs"
        $TestName = 'ClientSideEncryptionTest'
        New-Item -ItemType Directory -Force "$WorkDir/desktop/test", $logs | Out-Null
        $testSource = "$WorkDir/desktop/test/testclientsideencryption.cpp"
        $originalText = "class OriginalTest {`nprivate Q_SLOTS:`n    void existingTest() { }`n};`n"
        [IO.File]::WriteAllText($testSource, $originalText)
        $originalBytes = [Convert]::ToBase64String([IO.File]::ReadAllBytes($testSource))
        $script:legacyCompileCalls = 0
        $script:forceLegacyCompileFailure = $false
        function Invoke-Checked {
            param([string]$File, [string[]]$Arguments)
            if ($File -cne 'cmake' -or $Arguments[3] -cne 'ClientSideEncryptionTest') {
                throw 'Legacy diagnostic must rebuild only the existing test target.'
            }
            $modified = [IO.File]::ReadAllText($testSource)
            if (!$modified.Contains('void existingTest()') -or
                !$modified.Contains('void syntheticLegacyIvDelimiterCollision()') -or
                !$modified.Contains('QCOMPARE(EncryptionHelper::decryptStringSymmetric(key, legacy), expected);')) {
                throw 'Synthetic probe lost an original test or its failing assertion.'
            }
            $script:legacyCompileCalls++
            if ($script:forceLegacyCompileFailure) { throw 'forced synthetic compile failure' }
        }
        $block = [scriptblock]::Create($legacyProbe.Extent.Text)
        $env:NC_LEGACY_CIPHER_PROBE = 'false'
        & $block
        if ($script:legacyCompileCalls -ne 0) { throw 'Legacy diagnostic was not opt-in.' }
        $env:NC_LEGACY_CIPHER_PROBE = 'true'
        & $block
        if ([Convert]::ToBase64String([IO.File]::ReadAllBytes($testSource)) -cne $originalBytes) {
            throw 'Original test bytes were not restored after instrumentation.'
        }
        $script:forceLegacyCompileFailure = $true
        $failure = $null
        try { & $block } catch { $failure = $_.Exception.Message }
        if ($failure -cne 'forced synthetic compile failure' -or $script:legacyCompileCalls -ne 2 -or
            [Convert]::ToBase64String([IO.File]::ReadAllBytes($testSource)) -cne $originalBytes) {
            throw 'Failed diagnostic compilation was suppressed or source bytes were not restored.'
        }
    }
} finally {
    $env:NC_LEGACY_CIPHER_PROBE = $savedLegacyProbe
    Remove-Item -LiteralPath $probeFixture -Recurse -Force -ErrorAction SilentlyContinue
}
Write-Host 'Opt-in legacy diagnostic preserves original tests, restores source bytes and propagates compilation failure.'

# Actual stage environment setup/restoration, independent of native compilation.
& "$PSScriptRoot/test-stage-environment.ps1" -WorkDir (Join-Path ([IO.Path]::GetTempPath()) ('nc-env-test-' + [Guid]::NewGuid().ToString('N')))
# Translation deployment must cover every locale and bind both raw Base and
# generated merged catalogs to a receipt; a German sentinel alone is insufficient.
$translationFixture = Join-Path ([IO.Path]::GetTempPath()) ('nc-translation-test-' + [Guid]::NewGuid().ToString('N'))
try {
    $catalogRoot = "$translationFixture/deps/arm64-native/translations/Qt6"
    New-Item -ItemType Directory -Force $catalogRoot, "$translationFixture/payload/translations", "$translationFixture/logs", "$translationFixture/output" | Out-Null
    $magic = [Convert]::FromHexString('3cb86418caef9c95cd211cbf60a1bddd')
    foreach ($locale in @('de','fr')) {
        [IO.File]::WriteAllBytes("$catalogRoot/qtbase_$locale.qm", ($magic + [Text.Encoding]::UTF8.GetBytes("base-$locale")))
        [IO.File]::WriteAllBytes("$translationFixture/payload/translations/qt_$locale.qm", ($magic + [Text.Encoding]::UTF8.GetBytes("merged-$locale")))
    }
    $mergedBefore = (Get-FileHash "$translationFixture/payload/translations/qt_de.qm").Hash
    & "$PSScriptRoot/deploy-qt-translations.ps1" -WorkDir $translationFixture
    & "$PSScriptRoot/deploy-qt-translations.ps1" -WorkDir $translationFixture -Verify
    $report = Get-Content "$translationFixture/output/qt-translations-verification.json" -Raw | ConvertFrom-Json
    if ($report.baseCatalogs -ne 2 -or $report.mergedCatalogs -ne 2 -or
        (Get-FileHash "$translationFixture/payload/translations/qt_de.qm").Hash -cne $mergedBefore) {
        throw 'Translation deployer omitted a locale or changed a merged Qt catalog.'
    }
    foreach ($case in @('missing-german-source','missing-french-base','missing-french-merged','changed-base','changed-merged','invalid-source','invalid-merged','changed-receipt')) {
        $path = $null; $restoreBytes = $null
        switch ($case) {
            'missing-german-source' { $path = "$catalogRoot/qtbase_de.qm" }
            'missing-french-base' { $path = "$translationFixture/payload/translations/qtbase_fr.qm" }
            'missing-french-merged' { $path = "$translationFixture/payload/translations/qt_fr.qm" }
            'changed-base' { $path = "$translationFixture/payload/translations/qtbase_de.qm" }
            'changed-merged' { $path = "$translationFixture/payload/translations/qt_fr.qm" }
            'invalid-source' { $path = "$catalogRoot/qtbase_fr.qm" }
            'invalid-merged' { $path = "$translationFixture/payload/translations/qt_fr.qm" }
            'changed-receipt' { $path = "$translationFixture/logs/qt-translation-deployment.json" }
        }
        $restoreBytes = [IO.File]::ReadAllBytes($path)
        try {
            if ($case.StartsWith('missing-')) { Remove-Item -LiteralPath $path }
            elseif ($case.StartsWith('invalid-')) { [IO.File]::WriteAllBytes($path,[byte[]]::new(16)) }
            elseif ($case -eq 'changed-receipt') { '[]' | Set-Content $path }
            else { [IO.File]::WriteAllBytes($path, ($restoreBytes + [byte]1)) }
            $failure = $null
            try { & "$PSScriptRoot/deploy-qt-translations.ps1" -WorkDir $translationFixture -Verify }
            catch { $failure = $_.Exception.Message }
            if (!$failure) { throw "Translation verification accepted $case." }
        } finally { [IO.File]::WriteAllBytes($path,$restoreBytes) }
    }
    & "$PSScriptRoot/deploy-qt-translations.ps1" -WorkDir $translationFixture -Verify
    Write-Host 'Actual Qt translation deployer preserves merged catalogs, covers every locale and rejects eight missing/corrupt/tampered cases.'
} finally {
    Remove-Item -LiteralPath $translationFixture -Recurse -Force -ErrorAction SilentlyContinue
}
