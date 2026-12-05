#!/usr/bin/env python3
# SPDX-License-Identifier: GPL-2.0-or-later
"""Complete windeployqt's payload with non-Qt imports and documented dynamic loads."""
import argparse
import json
import pathlib
import shutil

from pe_audit import PE

# Qt's OpenSSL backend may resolve these with QLibrary rather than PE imports.
# Preserve hardware-token/PKCS#11 and old certificate/container compatibility.
DYNAMIC = {'libcrypto-3-arm64.dll': 'Qt OpenSSL runtime loading',
           'libssl-3-arm64.dll': 'Qt OpenSSL runtime loading',
           'libp11.dll': 'upstream PKCS#11 support',
           'pkcs11.dll': 'OpenSSL PKCS#11 engine',
           'pkcs11prov.dll': 'OpenSSL PKCS#11 provider',
           'legacy.dll': 'optional legacy certificate/container provider; activation and TLS policy unchanged'}


def deploy(payload, prefix):
    payload, prefix = pathlib.Path(payload), pathlib.Path(prefix)
    source = {p.name.lower(): p for p in (prefix / 'bin').glob('*.dll')}
    records = []

    def copy(name, reason):
        original = source[name]
        target = payload / original.name
        if not target.exists():
            shutil.copyfile(original, target)
            records.append({'path': target.name, 'source': 'deps/arm64-native/bin/' + original.name, 'reason': reason})

    for name, reason in DYNAMIC.items():
        if name not in source:
            raise ValueError('Required dynamically loaded runtime missing: ' + name)
        copy(name, reason)
    # No broad dependency DLL glob: tests/designer/host tooling are not runtimes.
    scanned = set()
    while True:
        paths = [p for p in payload.rglob('*') if p.is_file() and p.suffix.lower() in ('.exe', '.dll') and p not in scanned]
        if not paths:
            break
        for p in paths:
            scanned.add(p)
            for name in PE(p.read_bytes()).imports():
                if name in source:
                    copy(name, 'PE import of ' + p.relative_to(payload).as_posix())
    return records


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('payload')
    parser.add_argument('prefix')
    parser.add_argument('--output', required=True)
    args = parser.parse_args()
    pathlib.Path(args.output).write_text(json.dumps(deploy(args.payload, args.prefix), indent=2) + '\n')
