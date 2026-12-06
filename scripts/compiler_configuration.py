#!/usr/bin/env python3
# SPDX-License-Identifier: GPL-2.0-or-later
"""Check the generated MSVC commands, not just requested CMake options (N-01)."""
import argparse
import hashlib
import json
import pathlib
import re
import subprocess


def flags(text):
    # CMake's generated Windows commands quote executable/argument paths. All
    # policy switches are unquoted, whitespace-separated / or - options.
    return re.findall(r'(?<!\S)[/-]([^\s"\r\n]+)', text)


def require(command, expected, label):
    actual = flags(command)
    missing = set(expected) - set(actual)
    unsafe = [x for x in actual if (x.startswith('EH') and x != 'EHsc') or x in (
        'GR-', 'guard:cf-', 'guard:no', 'guard:cf,nochecks', 'GS-', 'D_HAS_EXCEPTIONS=0')]
    if missing or unsafe:
        raise ValueError(f'{label}: missing {sorted(missing)}; conflicting {unsafe}')


def inspect(build, commands, application=False):
    build = pathlib.Path(build)
    cache_bytes = (build / 'CMakeCache.txt').read_bytes()
    cache = {k: v.strip() for k, v in re.findall(r'^([A-Za-z_][A-Za-z0-9_-]*):[^=\r\n]+=(.*)$', cache_bytes.decode('utf-8-sig'), re.M)}
    baseline = json.loads((pathlib.Path(__file__).resolve().parents[1] /
                          'tests/fixtures/compiler-baseline-flags.json').read_text())['cacheFlags']
    differences = {}
    for name, original in baseline.items():
        value = cache.get(name)
        # A tiny C++-only probe has no C/RC cache. The application must have all
        # of the baseline families, including configuration-specific defaults.
        if value is None and not application:
            continue
        if value is None:
            raise ValueError('Missing baseline compiler/linker setting: ' + name)
        # CMP0117 NEW removes explicit /GR (MSVC still enables RTTI by default).
        # The 3.16 upstream project uses OLD; newer icon-tool projects use NEW.
        actual_flags, original_flags = set(flags(value)) - {'guard:cf'}, set(flags(original))
        if not application and name == 'CMAKE_CXX_FLAGS':
            actual_flags.discard('GR')
            original_flags.discard('GR')
        if actual_flags != original_flags:
            raise ValueError(f'Unexpected change to baseline {name}: {value!r} vs {original!r}')
        if value != original:
            differences[name] = {'baseline': original, 'effective': value}
    rows = json.loads((build / 'compile_commands.json').read_text(encoding='utf-8-sig'))
    if not rows:
        raise ValueError('No generated compilation commands')
    captured = json.loads((pathlib.Path(__file__).resolve().parents[1] /
                           'tests/fixtures/compiler-generated-baseline.json').read_text())
    targets = {}
    for row in rows:
        command = row['command']
        suffix = pathlib.PureWindowsPath(row['file']).suffix.lower()
        required = ['DWIN32', 'D_WINDOWS', 'guard:cf', 'O2', 'Ob2', 'DNDEBUG']
        if suffix in ('.cpp', '.cxx', '.cc'):
            required += ['EHsc'] + (['GR'] if application else [])
        elif suffix != '.c':
            raise ValueError('Unexpected compilation language: ' + row['file'])
        require(command, required, row['file'])
        runtime = set(flags(command)) & {'MD', 'MDd', 'MT', 'MTd'}
        if len(runtime) != 1 or runtime & {'MDd', 'MTd'}:
            raise ValueError('Missing or unexpected Release runtime: ' + row['file'])
        match = re.search(r'CMakeFiles[\\/]([^/\\\s]+)\.dir[\\/]', command)
        if not match:
            raise ValueError('Cannot identify compilation target: ' + row['file'])
        target = match[1]
        if application and target in captured['compileTargets']:
            require(command, flags(captured['compileTargets'][target]['flags']), target + ' complete baseline options')
        targets.setdefault(target, []).append({'file': row['file'], 'command': command})
    links = [line for line in commands.splitlines() if re.search(r'(?i)\blink\.exe["\s]', line)]
    if not links:
        raise ValueError('No generated executable/shared/MODULE link commands')
    for command in links:
        require(command.lower(), ['guard:cf', 'machine:arm64', 'incremental:no'], 'link command')
    if application:
        expected = {'nextcloud', 'nextcloudcmd', 'nextcloudsync', 'nextcloud_csync',
                    'NCContextMenu', 'NCOverlays', 'CfApiShellExtensions', 'NCMsiHelper64', 'NCUtil'}
        if expected - targets.keys():
            raise ValueError('Missing application/shell/helper targets: ' + str(sorted(expected - targets.keys())))
        for target in ('NCMsiHelper64',):
            if any('MT' not in flags(row['command']) for row in targets[target]):
                raise ValueError('Installer helper lost its static CRT: ' + target)
    return {'result': 'passed', 'cmakeCacheSha256': hashlib.sha256(cache_bytes).hexdigest(),
            'baselineRun': 47447450596, 'effectiveCacheFlags': {k: cache.get(k) for k in baseline},
            'baselineDifferences': differences, 'baselineTargetOptions': captured,
            'compileTargets': targets, 'linkCommands': links,
            'compilationCommands': len(rows), 'applicationCoverageRequired': application}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('build', type=pathlib.Path)
    parser.add_argument('--application', action='store_true')
    parser.add_argument('--output', required=True, type=pathlib.Path)
    args = parser.parse_args()
    commands = subprocess.check_output(['ninja', '-C', str(args.build), '-t', 'commands'], text=True)
    result = inspect(args.build, commands, args.application)
    args.output.write_text(json.dumps(result, indent=2) + '\n')
    print(f"Compiler policy: {result['compilationCommands']} commands; {len(result['compileTargets'])} targets; defaults + CFG preserved")


if __name__ == '__main__':
    main()
