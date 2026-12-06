# SPDX-License-Identifier: GPL-2.0-or-later
[CmdletBinding()]
param([Parameter(Mandatory)][string]$WorkDir)
. "$PSScriptRoot/common.ps1"
# Read the real application arguments. The probe must not have an independently
# maintained, correct set of flags while the application still uses broken ones.
$tokens = $null; $errors = $null
$ast = [Management.Automation.Language.Parser]::ParseFile("$PSScriptRoot/build-arm64.ps1", [ref]$tokens, [ref]$errors)
if ($errors) { throw 'Application script syntax error.' }
$arguments = $ast.Find({ param($node)
    $node -is [Management.Automation.Language.AssignmentStatementAst] -and $node.Left.Extent.Text -eq '$baseArgs'
}, $true)
$hardening = @($arguments.FindAll({ param($node)
    $node -is [Management.Automation.Language.StringConstantExpressionAst] -and
    $node.Value -match '^-DCMAKE_(C|CXX|EXE_LINKER|SHARED_LINKER|MODULE_LINKER)_FLAGS_INIT='
}, $true) | ForEach-Object { $_.Value })
if ($hardening.Count -ne 5) { throw 'Expected all five application INIT hardening fragments.' }
$probe = "$WorkDir/compiler-probe"
Invoke-Checked cmake (@('-S',"$script:ProjectRoot/tools/compiler-probe",'-B',$probe,'-G','Ninja',
    '-DCMAKE_BUILD_TYPE=Release','-DCMAKE_EXPORT_COMPILE_COMMANDS=ON',
    "-DCMAKE_RUNTIME_OUTPUT_DIRECTORY=$probe/output","-DCMAKE_LIBRARY_OUTPUT_DIRECTORY=$probe/output") + $hardening)
Invoke-Checked python @("$PSScriptRoot/compiler_configuration.py",$probe,'--output',"$WorkDir/logs/compiler-probe-configuration.json")
Invoke-Checked cmake @('--build',$probe)
Invoke-Checked ctest @('--test-dir',$probe,'--output-on-failure','--no-tests=error',
    '--output-log',"$WorkDir/logs/compiler-unwinding.log")
Invoke-Checked python @("$PSScriptRoot/pe_audit.py","$probe/output",'--require-mitigations',
    '--require-cxx-unwind','unwind_probe.exe','--require-cxx-unwind','unwind_shared.dll',
    '--require-cxx-unwind','unwind_module.dll','--output',"$WorkDir/logs/compiler-probe-pe.json")
# Diagnostic artifact retention only; these never enter the MSI payload.
New-Item -ItemType Directory -Force "$WorkDir/logs/compiler-probe-binaries" | Out-Null
Get-ChildItem "$probe/output" -File | Where-Object { $_.Extension -in '.exe','.dll' } |
    Copy-Item -Destination "$WorkDir/logs/compiler-probe-binaries/"
