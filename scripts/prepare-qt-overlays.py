#!/usr/bin/env python3
# SPDX-License-Identifier: GPL-2.0-or-later
"""Export immutable official recipes and register verbatim Qt security patches."""
import hashlib
import json
import pathlib
import re
import shutil
import subprocess
import sys

ROOT = pathlib.Path(__file__).resolve().parents[1]


def prepare(work):
    work = pathlib.Path(work)
    security = json.loads((ROOT / 'config/qt-security.json').read_text())
    manifest = json.loads((ROOT / 'patches/manifest.json').read_text())
    for port, tree in security['recipes'].items():
        if not re.fullmatch('qt[a-z0-9]+', port) or not re.fullmatch('[a-f0-9]{40}', tree):
            raise ValueError('Invalid Qt recipe identity')
        overlay = work / 'overlay' / port
        overlay.mkdir(parents=True, exist_ok=False)
        archive = work / (port + '-recipe.tar')
        subprocess.run(['git', '-C', str(work / 'vcpkg'), 'archive', '--format=tar',
                        '--output=' + str(archive), tree], check=True)
        subprocess.run(['tar', '-xf', str(archive), '-C', str(overlay)], check=True)
        patches = [p for p in manifest['patches'] if p['target'] == port]
        for p in patches:
            source = ROOT / p['path']
            if hashlib.sha256(source.read_bytes()).hexdigest() != p['sha256']:
                raise ValueError('Dependency patch hash mismatch: ' + p['path'])
            shutil.copyfile(source, overlay / source.name)
        recipe = overlay / 'portfile.cmake'
        text = recipe.read_text()
        # Append after the initial set, including the empty-quoted variant.
        pattern = r'(set\(\$\{PORT\}_PATCHES[^)]*\))'
        matches = list(re.finditer(pattern, text))
        if len(matches) != 1:
            raise ValueError('Qt recipe patch-list shape changed: ' + port)
        addition = '\nlist(APPEND ${PORT}_PATCHES\n' + ''.join('    ' + pathlib.Path(p['path']).name + '\n' for p in patches) + ')'
        text = text[:matches[0].end()] + addition + text[matches[0].end():]
        recipe.write_text(text, encoding='utf-8', newline='\n')
        if port == 'qtbase':
            # The installed helper configures every Qt module. SPDX tag:value
            # generation uses Qt's own CMake code and needs no extra pip tools.
            helper = overlay / 'cmake/qt_install_submodule.cmake'
            text = helper.read_text()
            needle = '    list(APPEND _qarg_OPTIONS "-DQT_NO_FORCE_SET_CMAKE_BUILD_TYPE:BOOL=ON")'
            if text.count(needle) != 1:
                raise ValueError('Qt configure helper shape changed')
            text = text.replace(needle, needle + '\n    list(APPEND _qarg_OPTIONS\n'
                '        "-DQT_GENERATE_SBOM:BOOL=ON"\n'
                '        "-DQT_SBOM_GENERATE_SPDX_V2:BOOL=ON"\n'
                '        "-DQT_SBOM_GENERATE_SPDX_V2_JSON:BOOL=OFF"\n'
                '        "-DQT_SBOM_GENERATE_CYDX_V1_6:BOOL=OFF")')
            helper.write_text(text, encoding='utf-8', newline='\n')


if __name__ == '__main__':
    prepare(sys.argv[1])
