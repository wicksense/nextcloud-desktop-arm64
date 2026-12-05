#!/usr/bin/env python3
# SPDX-License-Identifier: GPL-2.0-or-later
"""Omit one unused x64 compatibility DLL from Microsoft's ARM64 CRT directory.

The caller verifies the Microsoft source signature. Never remove a required
runtime or change the independent architecture auditor's acceptance rules.
"""
import argparse
import hashlib
import json
import pathlib

from pe_audit import ARM64, ARM64X, PE


def prune(payload, source):
    payload, source = pathlib.Path(payload), pathlib.Path(source)
    name = 'vcruntime140_1.dll'
    if source.name.lower() != name:
        raise ValueError('Only the reviewed compatibility CRT can be considered')
    target = payload / name
    data = target.read_bytes()
    if data != source.read_bytes():
        raise ValueError('Payload CRT differs from the verified Microsoft source')
    machine = PE(data).machine
    result = {'name': name, 'machine': f'{machine:04x}',
              'sha256': hashlib.sha256(data).hexdigest(), 'omitted': False}
    if machine in (ARM64, ARM64X):
        return result
    if machine != 0x8664:
        raise ValueError('Unexpected compatibility CRT architecture')
    for path in payload.rglob('*'):
        if not path.is_file() or path == target or path.suffix.lower() not in ('.exe', '.dll', '.drv', '.pyd'):
            continue
        image = path.read_bytes()
        # Covers regular/delay imports, forwarded exports and literal dynamic
        # references in either common Windows string encoding. Fail closed.
        if (name in PE(image).imports() or b'vcruntime140_1' in image.lower()
                or 'vcruntime140_1'.encode('utf-16le') in image.lower()):
            raise ValueError(f'Required x64 CRT referenced by {path}; correct the dependency')
    target.unlink()
    result['omitted'] = True
    result['reason'] = 'Unused x64 compatibility component; no packaged PE references it'
    return result


if __name__ == '__main__':
    parser = argparse.ArgumentParser()
    parser.add_argument('payload')
    parser.add_argument('source')
    parser.add_argument('--output', required=True)
    args = parser.parse_args()
    result = prune(args.payload, args.source)
    pathlib.Path(args.output).write_text(json.dumps(result, indent=2) + '\n')
    print(json.dumps(result))
