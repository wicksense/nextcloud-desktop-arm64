# SPDX-License-Identifier: GPL-2.0-or-later
function Test-IconRenderer {
    param([string]$WorkDir, [string]$SvgPath)
    $renderer = "$WorkDir/icon-tools/nc-svg-render.exe"
    $smokePng = "$WorkDir/icon-tools/renderer-smoke.png"
    $oldDebugPlugins = $env:QT_DEBUG_PLUGINS
    $env:QT_DEBUG_PLUGINS = '1'
    try {
        $render = Start-Process $renderer -ArgumentList @('-w','16','-h','16',
            $SvgPath,'-o',$smokePng) -PassThru -NoNewWindow `
            -RedirectStandardOutput "$WorkDir/logs/svg-render.stdout.log" -RedirectStandardError "$WorkDir/logs/svg-render.stderr.log"
        if (!$render.WaitForExit(45000)) { $render.Kill(); throw 'SVG smoke test timed out; inspect svg-render.stderr.log.' }
        if ($render.ExitCode -ne 0) { throw "SVG smoke test failed ($($render.ExitCode)); inspect svg-render.stderr.log." }
        $png = [IO.File]::ReadAllBytes($smokePng)
        if ($png.Length -lt 24 -or ($png[0..7] -join ',') -ne '137,80,78,71,13,10,26,10' -or
            ($png[16..23] -join ',') -ne '0,0,0,16,0,0,0,16') { throw 'SVG smoke test did not produce a 16x16 PNG.' }
    } finally { $env:QT_DEBUG_PLUGINS = $oldDebugPlugins }
}
