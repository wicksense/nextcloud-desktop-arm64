# SPDX-License-Identifier: GPL-2.0-or-later
[CmdletBinding()]
param(
    [string]$WorkDir = "$PSScriptRoot/../.work/build",
    [ValidatePattern('^(v[0-9]+\.[0-9]+\.[0-9]+)?$')][string]$UpstreamTag,
    [ValidatePattern('^([a-f0-9]{40})?$')][string]$ExpectedCommit
)
. "$PSScriptRoot/common.ps1"
$lock = Read-Lock
$WorkDir = [IO.Path]::GetFullPath($WorkDir)
New-Item -ItemType Directory -Force $WorkDir | Out-Null
$source = "$WorkDir/desktop"
if (!$UpstreamTag) { $UpstreamTag = $lock.upstream.tag; $ExpectedCommit = $lock.upstream.commit }
if ($UpstreamTag -ceq $lock.upstream.tag -and $ExpectedCommit -and $ExpectedCommit -cne $lock.upstream.commit) {
    throw 'Approved tag commit cannot be overridden.'
}
if ($UpstreamTag -ceq $lock.upstream.tag) { $ExpectedCommit = $lock.upstream.commit }
if (Test-Path $source) { throw "Source already exists: $source. Use a fresh work directory." }
Invoke-Checked git @('init', $source)
Invoke-Checked git @('-C', $source, 'remote', 'add', 'origin', $lock.upstream.repository)
Invoke-Checked git @('-C', $source, 'fetch', '--no-tags', '--depth=1', 'origin', "refs/tags/${UpstreamTag}:refs/tags/${UpstreamTag}")
$commit = (& git -C $source rev-parse "refs/tags/${UpstreamTag}^{commit}").Trim()
if ($LASTEXITCODE -ne 0 -or $commit -cnotmatch '^[a-f0-9]{40}$') { throw 'Cannot resolve official tag.' }
if ($ExpectedCommit -and $commit -cne $ExpectedCommit) { throw 'Upstream tag has moved or candidate SHA is incorrect.' }
Invoke-Checked git @('-C', $source, '-c', 'core.hooksPath=NUL', 'checkout', '--detach', $commit)
$version = $UpstreamTag.Substring(1)
$versionText = Get-Content "$source/VERSION.cmake" -Raw
$parts = $version.Split('.')
foreach ($i in 0..2) {
    $field = @('MAJOR','MINOR','PATCH')[$i]
    if ($versionText -notmatch "set\(MIRALL_VERSION_$field\s+$($parts[$i])\)") { throw 'Tag and source version disagree.' }
}
@{ repository = $lock.upstream.repository; tag = $UpstreamTag; version = $version; commit = $commit;
   candidate = ($commit -cne $lock.upstream.commit) } | ConvertTo-Json | Set-Content "$WorkDir/source-lock.json" -Encoding utf8
